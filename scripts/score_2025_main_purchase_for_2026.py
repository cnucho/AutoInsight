from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, Pool
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


RANDOM_SEED = 42
WEIGHT_COL = "WT"
FALLBACK_FEATURES = [
    "Q1901",
    "Q190204",
    "Q190202",
    "Q190210",
    "DEMO02",
    "DEMO09",
    "DEMO08",
    "DQ08",
    "DQ05",
    "DQ0801",
    "Q191102",
    "DQ04",
]


def normalize_weight(series: pd.Series) -> pd.Series:
    weight = pd.to_numeric(series, errors="coerce").fillna(1.0)
    weight = weight.where(weight > 0, 1.0)
    return weight.astype(float)


def weighted_mean(values: pd.Series, weights: pd.Series) -> float:
    v = pd.to_numeric(values, errors="coerce")
    w = normalize_weight(weights)
    mask = v.notna() & w.notna()
    if not mask.any():
        return float("nan")
    return float(np.average(v[mask], weights=w[mask]))


def weighted_quantile(values: np.ndarray, weights: np.ndarray, quantile: float) -> float:
    if len(values) == 0:
        return float("nan")
    order = np.argsort(values)
    values = values[order]
    weights = weights[order]
    cumulative = np.cumsum(weights)
    total = cumulative[-1]
    if total <= 0:
        return float(np.quantile(values, quantile))
    target = quantile * total
    return float(np.interp(target, cumulative, values))


def load_model_spec(out_dir: Path) -> tuple[list[str], dict[str, Any]]:
    recommendation_path = out_dir / "minimal_feature_recommendation.json"
    params_path = out_dir / "catboost_best_params_main_conversion_1y.json"
    if not params_path.exists():
        raise FileNotFoundError("catboost_best_params_main_conversion_1y.json not found.")

    params_raw = json.loads(params_path.read_text(encoding="utf-8"))
    params = {
        "depth": int(params_raw["depth"]),
        "learning_rate": float(params_raw["learning_rate"]),
        "l2_leaf_reg": float(params_raw["l2_leaf_reg"]),
        "bagging_temperature": float(params_raw["bagging_temperature"]),
        "random_strength": float(params_raw["random_strength"]),
        "rsm": float(params_raw["rsm"]),
        "min_data_in_leaf": int(params_raw["min_data_in_leaf"]),
        "border_count": int(params_raw["border_count"]),
    }

    features = FALLBACK_FEATURES
    if recommendation_path.exists():
        recommendation = json.loads(recommendation_path.read_text(encoding="utf-8"))
        features = recommendation["recommendations"]["main_conversion_1y"]["selected_features"]

    return features, params


def load_data(csv_path: Path, feature_cols: list[str]) -> pd.DataFrame:
    usecols = [
        "IDX",
        "YEAR",
        "PANEL_Yes",
        "B",
        "WT",
        "WT2",
    ] + feature_cols
    headers = pd.read_csv(csv_path, encoding="utf-8-sig", nrows=0).columns.tolist()
    usecols = [c for c in usecols if c in headers]
    df = pd.read_csv(csv_path, encoding="utf-8-sig", usecols=usecols, low_memory=False)
    for c in usecols:
        if c == "IDX":
            continue
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["YEAR"] = df["YEAR"].astype("Int64")
    return df


def make_linked_panel(df: pd.DataFrame) -> pd.DataFrame:
    base = (
        df.sort_values(["IDX", "YEAR"])
        .drop_duplicates(["IDX", "YEAR"], keep="first")
        .copy()
    )
    nxt = base[["IDX", "YEAR", "B"]].copy()
    nxt["YEAR"] = nxt["YEAR"] - 1
    nxt = nxt.rename(columns={"B": "B_next1"})

    panel = base.merge(nxt, on=["IDX", "YEAR"], how="inner")
    panel = panel[panel["YEAR"].between(2019, 2024)].copy()
    panel = panel[panel["Q1901"].isin([1, 2, 3])].copy()
    panel = panel[panel["B_next1"].isin([1, 3])].copy()
    panel["y_main"] = (panel["B_next1"] == 1).astype(int)
    panel[WEIGHT_COL] = normalize_weight(panel[WEIGHT_COL])
    return panel


def prepare_features(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    work = df.copy()
    for col in feature_cols:
        work[col] = work[col].fillna(-999).astype(str)
    return work


def fit_deployment_model(
    panel: pd.DataFrame,
    feature_cols: list[str],
    params: dict[str, Any],
) -> tuple[CatBoostClassifier, LogisticRegression, dict[str, float], list[str]]:
    available_features = [c for c in feature_cols if c in panel.columns]
    train = panel[panel["YEAR"].between(2019, 2023)].copy()
    calib = panel[panel["YEAR"] == 2024].copy()

    available_features = [c for c in available_features if train[c].notna().any()]
    train = prepare_features(train, available_features)
    calib = prepare_features(calib, available_features)

    train_pool = Pool(
        train[available_features],
        label=train["y_main"],
        weight=train[WEIGHT_COL],
        cat_features=list(range(len(available_features))),
    )
    calib_pool = Pool(
        calib[available_features],
        label=calib["y_main"],
        weight=calib[WEIGHT_COL],
        cat_features=list(range(len(available_features))),
    )

    model = CatBoostClassifier(
        loss_function="Logloss",
        eval_metric="AUC",
        iterations=1200,
        od_type="Iter",
        od_wait=80,
        thread_count=-1,
        random_seed=RANDOM_SEED,
        auto_class_weights="Balanced",
        verbose=False,
        **params,
    )
    model.fit(train_pool, eval_set=calib_pool, use_best_model=True)

    raw_calib = model.predict(
        calib[available_features],
        prediction_type="RawFormulaVal",
    )
    calibrator = LogisticRegression(solver="lbfgs", max_iter=1000)
    calibrator.fit(
        np.asarray(raw_calib).reshape(-1, 1),
        calib["y_main"].to_numpy(),
        sample_weight=calib[WEIGHT_COL].to_numpy(),
    )

    prob_calib = calibrator.predict_proba(np.asarray(raw_calib).reshape(-1, 1))[:, 1]
    metrics = {
        "calibration_2024_weighted_roc_auc": float(
            roc_auc_score(
                calib["y_main"],
                prob_calib,
                sample_weight=calib[WEIGHT_COL],
            )
        ),
        "calibration_2024_weighted_pr_auc": float(
            average_precision_score(
                calib["y_main"],
                prob_calib,
                sample_weight=calib[WEIGHT_COL],
            )
        ),
        "calibration_2024_weighted_brier": float(
            brier_score_loss(
                calib["y_main"],
                prob_calib,
                sample_weight=calib[WEIGHT_COL],
            )
        ),
        "calibration_2024_unweighted_roc_auc": float(
            roc_auc_score(calib["y_main"], prob_calib)
        ),
        "calibration_2024_unweighted_pr_auc": float(
            average_precision_score(calib["y_main"], prob_calib)
        ),
        "calibration_2024_unweighted_brier": float(
            brier_score_loss(calib["y_main"], prob_calib)
        ),
    }
    return model, calibrator, metrics, available_features


def assign_weighted_score_bands(scored: pd.DataFrame) -> pd.DataFrame:
    work = scored.sort_values("pred_main_purchase_2026", ascending=False).copy()
    work["cum_weight_share_desc"] = work[WEIGHT_COL].cumsum() / work[WEIGHT_COL].sum()

    work["score_band_5"] = np.select(
        [
            work["cum_weight_share_desc"] <= 0.10,
            work["cum_weight_share_desc"] <= 0.30,
            work["cum_weight_share_desc"] <= 0.70,
            work["cum_weight_share_desc"] <= 0.90,
        ],
        ["very_high", "high", "medium", "low"],
        default="very_low",
    )
    return work


def build_segment_summary(scored: pd.DataFrame) -> pd.DataFrame:
    segment_specs = [
        ("Q1901", "purchase_intention"),
        ("Q190202", "plan_first_vehicle_class"),
        ("Q190210", "plan_first_import_public_luxury"),
        ("DEMO02", "age_band_10yr"),
        ("DEMO08", "household_income_band"),
        ("DQ08", "household_income_detail"),
        ("DEMO09", "region_13"),
        ("DQ05", "housing_type"),
        ("score_band_5", "score_band_5"),
        ("PANEL_Yes", "ci_panel_flag"),
    ]

    rows: list[dict[str, Any]] = []
    for col, segment_name in segment_specs:
        if col not in scored.columns:
            continue
        temp = scored[scored[col].notna()].copy()
        grouped = temp.groupby(col, dropna=True)
        for value, g in grouped:
            rows.append(
                {
                    "segment": segment_name,
                    "segment_value": str(value),
                    "n_rows": int(len(g)),
                    "weight_sum": float(g[WEIGHT_COL].sum()),
                    "weighted_mean_pred_main_purchase_2026": weighted_mean(
                        g["pred_main_purchase_2026"],
                        g[WEIGHT_COL],
                    ),
                    "weighted_expected_purchasers_2026": float(
                        (g["pred_main_purchase_2026"] * g[WEIGHT_COL]).sum()
                    ),
                }
            )
    return pd.DataFrame(rows)


def build_summary(
    df_2025: pd.DataFrame,
    scored: pd.DataFrame,
    features: list[str],
    metrics: dict[str, float],
) -> dict[str, Any]:
    weight_total_all = float(normalize_weight(df_2025[WEIGHT_COL]).sum())
    weight_total_scored = float(scored[WEIGHT_COL].sum())
    weighted_mean_prob = weighted_mean(scored["pred_main_purchase_2026"], scored[WEIGHT_COL])
    weighted_expected = float((scored["pred_main_purchase_2026"] * scored[WEIGHT_COL]).sum())
    unweighted_mean_prob = float(scored["pred_main_purchase_2026"].mean())

    top10 = scored[scored["score_band_5"] == "very_high"].copy()
    top30 = scored[scored["score_band_5"].isin(["very_high", "high"])].copy()

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "target_definition": "Predict whether a 2025 respondent will make an actual vehicle purchase in 2026.",
        "deployment_design": {
            "train_base_years": [2019, 2020, 2021, 2022, 2023],
            "calibration_base_year": 2024,
            "scoring_year": 2025,
            "weight_variable_used": WEIGHT_COL,
            "scoreable_population": "2025 respondents with valid Q1901 in {1,2,3}",
        },
        "features_used": features,
        "counts": {
            "rows_2025_all": int(len(df_2025)),
            "rows_2025_scoreable": int(len(scored)),
            "weight_sum_2025_all": weight_total_all,
            "weight_sum_2025_scoreable": weight_total_scored,
        },
        "prediction_summary_2025": {
            "weighted_mean_pred_main_purchase_2026": weighted_mean_prob,
            "unweighted_mean_pred_main_purchase_2026": unweighted_mean_prob,
            "weighted_expected_purchasers_2026": weighted_expected,
            "weighted_top10_population_mean_probability": weighted_mean(
                top10["pred_main_purchase_2026"],
                top10[WEIGHT_COL],
            ),
            "weighted_top10_population_share_of_expected_purchasers": float(
                (top10["pred_main_purchase_2026"] * top10[WEIGHT_COL]).sum() / weighted_expected
            )
            if weighted_expected > 0
            else float("nan"),
            "weighted_top30_population_mean_probability": weighted_mean(
                top30["pred_main_purchase_2026"],
                top30[WEIGHT_COL],
            ),
            "weighted_top30_population_share_of_expected_purchasers": float(
                (top30["pred_main_purchase_2026"] * top30[WEIGHT_COL]).sum() / weighted_expected
            )
            if weighted_expected > 0
            else float("nan"),
        },
        "calibration_2024_metrics": metrics,
    }
    return summary


def main() -> None:
    base_dir = Path.cwd()
    csv_path = base_dir / "auto.csv"
    out_dir = base_dir / "parsed_output" / "modeling_assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not csv_path.exists():
        raise FileNotFoundError("auto.csv not found.")

    feature_cols, params = load_model_spec(out_dir)
    raw = load_data(csv_path, feature_cols)
    panel = make_linked_panel(raw)

    model, calibrator, metrics, features_used = fit_deployment_model(
        panel=panel,
        feature_cols=feature_cols,
        params=params,
    )

    df_2025 = raw[raw["YEAR"] == 2025].copy()
    df_2025[WEIGHT_COL] = normalize_weight(df_2025[WEIGHT_COL])
    df_2025["scoreable_for_2026_model"] = df_2025["Q1901"].isin([1, 2, 3]).astype(int)
    df_2025["pred_main_purchase_2026"] = np.nan
    df_2025["score_band_5"] = pd.NA

    scoreable = df_2025[df_2025["scoreable_for_2026_model"] == 1].copy()
    scoreable = prepare_features(scoreable, features_used)
    raw_score = model.predict(
        scoreable[features_used],
        prediction_type="RawFormulaVal",
    )
    prob_2026 = calibrator.predict_proba(np.asarray(raw_score).reshape(-1, 1))[:, 1]
    scoreable["pred_main_purchase_2026"] = prob_2026
    scoreable = assign_weighted_score_bands(scoreable)

    df_2025.loc[scoreable.index, "pred_main_purchase_2026"] = scoreable["pred_main_purchase_2026"]
    df_2025.loc[scoreable.index, "score_band_5"] = scoreable["score_band_5"]

    summary = build_summary(df_2025, scoreable, features_used, metrics)
    segment_summary = build_segment_summary(scoreable)

    score_output_cols = [
        "IDX",
        "YEAR",
        "PANEL_Yes",
        "WT",
        "WT2",
        "scoreable_for_2026_model",
        "pred_main_purchase_2026",
        "score_band_5",
    ] + [c for c in features_used if c in df_2025.columns]
    score_output = df_2025[score_output_cols].copy()

    spec = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "weight_variable_used": WEIGHT_COL,
        "selected_features": features_used,
        "catboost_params": params,
        "notes": [
            "Deployment model keeps temporal order: train on 2019-2023 linked rows, calibrate on 2024 linked rows, score 2025 rows.",
            "Scores are produced only for 2025 rows with valid Q1901 in {1,2,3}.",
            "WT is used in model fitting, calibration, and all summary statistics.",
        ],
    }

    score_path = out_dir / "predicted_2026_main_purchase_from_2025.csv"
    summary_path = out_dir / "predicted_2026_main_purchase_from_2025_summary.json"
    segment_path = out_dir / "predicted_2026_main_purchase_from_2025_segments.csv"
    spec_path = out_dir / "predicted_2026_main_purchase_from_2025_spec.json"

    score_output.to_csv(score_path, index=False, encoding="utf-8-sig")
    segment_summary.to_csv(segment_path, index=False, encoding="utf-8-sig")
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    spec_path.write_text(
        json.dumps(spec, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(json.dumps({"score_path": str(score_path), "summary_path": str(summary_path), "segment_path": str(segment_path), "spec_path": str(spec_path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
