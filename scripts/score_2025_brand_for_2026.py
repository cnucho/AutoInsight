from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss, top_k_accuracy_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


RANDOM_SEED = 42
WEIGHT_COL = "WT"
TOP_BRAND_COUNT = 8
OTHER_BRAND_LABEL = "OTHER"

BRAND_FEATURES = [
    "Q1901",
    "Q190201",
    "Q191101",
    "Q190202",
    "Q191102",
    "Q190204",
    "Q191104",
    "Q190208",
    "Q191108",
    "Q190210",
    "Q191110",
    "Q01010101",
    "Q01010102",
    "Q01010108",
    "Q01010110",
    "DEMO01",
    "DEMO02",
    "DEMO04",
    "DEMO07",
    "DEMO08",
    "DEMO09",
    "DQ02",
    "DQ04",
    "DQ05",
    "DQ06",
    "DQ07",
    "DQ08",
    "DQ0801",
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


def load_label_map(base_dir: Path) -> dict[int, str]:
    path = base_dir / "parsed_output" / "variable_value_labels_long.csv"
    if not path.exists():
        return {}
    labels = pd.read_csv(path, encoding="utf-8-sig")
    labels["variable_name"] = labels["variable_name"].astype(str)
    sub = labels[labels["variable_name"] == "Q01010101"].copy()
    sub["code"] = pd.to_numeric(sub["code"], errors="coerce")
    sub = sub[sub["code"].notna()].drop_duplicates(subset=["code"], keep="last")
    return {int(row["code"]): str(row["label"]) for _, row in sub.iterrows()}


def load_data(csv_path: Path, feature_cols: list[str]) -> pd.DataFrame:
    usecols = [
        "IDX",
        "YEAR",
        "PANEL_Yes",
        "B",
        "Q01010101",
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
    df[WEIGHT_COL] = normalize_weight(df[WEIGHT_COL])
    return df


def make_linked_brand_panel(df: pd.DataFrame) -> pd.DataFrame:
    base = (
        df.sort_values(["IDX", "YEAR"])
        .drop_duplicates(["IDX", "YEAR"], keep="first")
        .copy()
    )
    nxt = base[["IDX", "YEAR", "B", "Q01010101"]].copy()
    nxt["YEAR"] = nxt["YEAR"] - 1
    nxt = nxt.rename(columns={"B": "B_next1", "Q01010101": "brand_next1"})

    panel = base.merge(nxt, on=["IDX", "YEAR"], how="inner")
    panel = panel[panel["YEAR"].between(2019, 2024)].copy()
    panel = panel[panel["Q1901"].isin([1, 2, 3])].copy()
    panel = panel[panel["B_next1"].isin([1, 3])].copy()
    panel["brand_task_eligible"] = (
        (panel["B_next1"] == 1) & panel["brand_next1"].notna()
    )
    return panel


def prepare_features(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    work = df.copy()
    for col in feature_cols:
        work[col] = work[col].fillna(-999).astype(str)
    return work


def pick_top_brand_codes(train_brand_rows: pd.DataFrame) -> list[int]:
    counts = (
        train_brand_rows["brand_next1"]
        .dropna()
        .astype(int)
        .value_counts()
        .sort_values(ascending=False)
    )
    return counts.head(TOP_BRAND_COUNT).index.astype(int).tolist()


def assign_brand_bucket(series: pd.Series, top_brand_codes: list[int]) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    mapped = values.where(values.isin(top_brand_codes), other=np.nan)
    out = mapped.astype("Int64").astype(str)
    out = out.where(mapped.notna(), OTHER_BRAND_LABEL)
    return out


def weighted_top_k_accuracy(
    y_true: np.ndarray,
    y_score: np.ndarray,
    labels: list[str],
    k: int,
    sample_weight: np.ndarray,
) -> float:
    return float(
        top_k_accuracy_score(
            y_true,
            y_score,
            k=k,
            labels=labels,
            sample_weight=sample_weight,
        )
    )


def evaluate_split(
    y_true: pd.Series,
    pred_labels: np.ndarray,
    pred_proba: np.ndarray,
    class_labels: list[str],
    sample_weight: pd.Series,
) -> dict[str, float]:
    weights = normalize_weight(sample_weight)
    return {
        "weighted_top1_accuracy": float(
            accuracy_score(y_true, pred_labels, sample_weight=weights)
        ),
        "weighted_top3_accuracy": weighted_top_k_accuracy(
            y_true.to_numpy(),
            pred_proba,
            class_labels,
            k=min(3, len(class_labels)),
            sample_weight=weights.to_numpy(),
        ),
        "weighted_macro_f1": float(
            f1_score(
                y_true,
                pred_labels,
                labels=class_labels,
                average="macro",
                sample_weight=weights,
                zero_division=0,
            )
        ),
        "weighted_log_loss": float(
            log_loss(
                y_true,
                pred_proba,
                labels=class_labels,
                sample_weight=weights.to_numpy(),
            )
        ),
    }


def evaluate_label_predictions(
    y_true: pd.Series,
    pred_labels: np.ndarray,
    class_labels: list[str],
    sample_weight: pd.Series,
) -> dict[str, float]:
    weights = normalize_weight(sample_weight)
    return {
        "weighted_top1_accuracy": float(
            accuracy_score(y_true, pred_labels, sample_weight=weights)
        ),
        "weighted_macro_f1": float(
            f1_score(
                y_true,
                pred_labels,
                labels=class_labels,
                average="macro",
                sample_weight=weights,
                zero_division=0,
            )
        ),
    }


def train_multiclass_model(
    train: pd.DataFrame,
    features: list[str],
) -> Pipeline:
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
        ]
    )
    preprocessor = ColumnTransformer(
        transformers=[("cat", categorical_transformer, features)]
    )
    model = LogisticRegression(
        max_iter=2500,
        solver="saga",
        class_weight="balanced",
        n_jobs=1,
        random_state=RANDOM_SEED,
    )
    pipe = Pipeline(steps=[("prep", preprocessor), ("model", model)])
    pipe.fit(
        train[features],
        train["brand_target"],
        model__sample_weight=train[WEIGHT_COL].to_numpy(),
    )
    return pipe


def train_switch_model(
    train: pd.DataFrame,
    switch_features: list[str],
) -> Pipeline:
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
        ]
    )
    preprocessor = ColumnTransformer(
        transformers=[("cat", categorical_transformer, switch_features)]
    )
    model = LogisticRegression(
        max_iter=2500,
        solver="saga",
        class_weight="balanced",
        n_jobs=1,
        random_state=RANDOM_SEED,
    )
    pipe = Pipeline(steps=[("prep", preprocessor), ("model", model)])
    pipe.fit(
        train[switch_features],
        train["plan1_wrong"],
        model__sample_weight=train[WEIGHT_COL].to_numpy(),
    )
    return pipe


def read_purchase_scores(path: Path) -> pd.DataFrame:
    cols = [
        "IDX",
        "YEAR",
        "scoreable_for_2026_model",
        "pred_main_purchase_2026",
        "score_band_5",
    ]
    purchase = pd.read_csv(path, encoding="utf-8-sig", usecols=cols, low_memory=False)
    purchase["YEAR"] = pd.to_numeric(purchase["YEAR"], errors="coerce").astype("Int64")
    return purchase


def main() -> None:
    base_dir = Path.cwd()
    csv_path = base_dir / "auto.csv"
    out_dir = base_dir / "parsed_output" / "modeling_assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not csv_path.exists():
        raise FileNotFoundError("auto.csv not found.")

    label_map = load_label_map(base_dir)
    raw = load_data(csv_path, BRAND_FEATURES)
    panel = make_linked_brand_panel(raw)

    eligible = panel[panel["brand_task_eligible"]].copy()
    train_dev = eligible[eligible["YEAR"].between(2019, 2022)].copy()
    valid = eligible[eligible["YEAR"] == 2023].copy()
    test = eligible[eligible["YEAR"] == 2024].copy()

    top_brand_codes = pick_top_brand_codes(train_dev)
    top_brand_labels = {str(code): label_map.get(code, str(code)) for code in top_brand_codes}

    for frame in [eligible, train_dev, valid, test]:
        frame["brand_target"] = assign_brand_bucket(frame["brand_next1"], top_brand_codes)
        frame["plan1_brand"] = assign_brand_bucket(frame["Q190201"], top_brand_codes)
        frame["plan2_brand"] = assign_brand_bucket(frame["Q191101"], top_brand_codes)
        frame["plan1_wrong"] = (frame["plan1_brand"] != frame["brand_target"]).astype(int)

    features = [c for c in BRAND_FEATURES if c in eligible.columns and train_dev[c].notna().any()]
    train_dev = prepare_features(train_dev, features)
    valid = prepare_features(valid, features)
    test = prepare_features(test, features)
    switch_features = features + ["plan1_brand", "plan2_brand"]

    oot_model = train_multiclass_model(train_dev, features)
    class_labels = oot_model.named_steps["model"].classes_.tolist()
    class_index = {label: idx for idx, label in enumerate(class_labels)}

    for frame in [valid, test]:
        pred_proba = oot_model.predict_proba(frame[features])
        frame["model_pred"] = oot_model.predict(frame[features]).reshape(-1)
        frame["model_topprob"] = pred_proba.max(axis=1)
        frame["model_plan1_prob"] = [
            pred_proba[i, class_index[label]] if label in class_index else 0.0
            for i, label in enumerate(frame["plan1_brand"])
        ]

    metric_rows: list[dict[str, Any]] = []
    for split_name, frame in [("train_2019_2022", train_dev), ("valid_2023", valid), ("test_2024", test)]:
        pred_proba = oot_model.predict_proba(frame[features])
        pred_label = oot_model.predict(frame[features]).reshape(-1)
        metrics = evaluate_split(
            frame["brand_target"],
            pred_label,
            pred_proba,
            class_labels,
            frame[WEIGHT_COL],
        )
        metric_rows.append(
            {
                "split": split_name,
                "n": int(len(frame)),
                "n_unique_target_brands": int(frame["brand_target"].nunique()),
                **metrics,
            }
        )

    switch_model = train_switch_model(train_dev, switch_features)
    valid["switch_to_model_prob"] = switch_model.predict_proba(valid[switch_features])[:, 1]
    test["switch_to_model_prob"] = switch_model.predict_proba(test[switch_features])[:, 1]

    threshold_grid = np.linspace(0.05, 0.95, 19)
    valid_threshold_rows: list[dict[str, Any]] = []
    best_threshold = 0.5
    best_valid_acc = -1.0
    for threshold in threshold_grid:
        pred = np.where(
            valid["switch_to_model_prob"] >= threshold,
            valid["model_pred"],
            valid["plan1_brand"],
        )
        eval_row = evaluate_label_predictions(
            valid["brand_target"],
            pred,
            class_labels,
            valid[WEIGHT_COL],
        )
        valid_threshold_rows.append(
            {
                "threshold": float(threshold),
                **eval_row,
            }
        )
        if eval_row["weighted_top1_accuracy"] > best_valid_acc:
            best_valid_acc = eval_row["weighted_top1_accuracy"]
            best_threshold = float(threshold)

    valid_threshold_df = pd.DataFrame(valid_threshold_rows)
    threshold_path = out_dir / "brand_hybrid_threshold_search_valid2023.csv"
    valid_threshold_df.to_csv(threshold_path, index=False, encoding="utf-8-sig")

    baseline_test = evaluate_label_predictions(
        test["brand_target"],
        test["plan1_brand"].to_numpy(),
        class_labels,
        test[WEIGHT_COL],
    )
    hybrid_test_pred = np.where(
        test["switch_to_model_prob"] >= best_threshold,
        test["model_pred"],
        test["plan1_brand"],
    )
    hybrid_test = evaluate_label_predictions(
        test["brand_target"],
        hybrid_test_pred,
        class_labels,
        test[WEIGHT_COL],
    )

    metrics_df = pd.DataFrame(metric_rows)
    metrics_path = out_dir / "brand_prediction_oot_metrics.csv"
    metrics_df.to_csv(metrics_path, index=False, encoding="utf-8-sig")

    deployment_rows = eligible[eligible["YEAR"].between(2019, 2023)].copy()
    deployment_rows["brand_target"] = assign_brand_bucket(
        deployment_rows["brand_next1"],
        top_brand_codes,
    )
    deployment_rows = prepare_features(deployment_rows, features)
    deploy_model = train_multiclass_model(deployment_rows, features)
    deploy_switch_model = train_switch_model(deployment_rows, switch_features)

    df_2025 = raw[raw["YEAR"] == 2025].copy()
    df_2025["scoreable_for_2026_brand_model"] = df_2025["Q1901"].isin([1, 2, 3]).astype(int)
    scoreable = df_2025[df_2025["scoreable_for_2026_brand_model"] == 1].copy()
    scoreable["plan1_brand"] = assign_brand_bucket(scoreable["Q190201"], top_brand_codes)
    scoreable["plan2_brand"] = assign_brand_bucket(scoreable["Q191101"], top_brand_codes)
    scoreable = prepare_features(scoreable, features)

    brand_proba = deploy_model.predict_proba(scoreable[features])
    brand_classes = deploy_model.named_steps["model"].classes_.tolist()
    deploy_class_index = {label: idx for idx, label in enumerate(brand_classes)}
    top1_idx = brand_proba.argmax(axis=1)
    top3_order = np.argsort(-brand_proba, axis=1)[:, : min(3, len(brand_classes))]

    scoreable["pred_brand_top1_code"] = [brand_classes[i] for i in top1_idx]
    scoreable["pred_brand_top1_label"] = [
        top_brand_labels.get(code, OTHER_BRAND_LABEL) for code in scoreable["pred_brand_top1_code"]
    ]
    scoreable["pred_brand_top1_conditional_prob"] = brand_proba.max(axis=1)
    scoreable["pred_brand_plan1_conditional_prob"] = [
        brand_proba[i, deploy_class_index[label]] if label in deploy_class_index else 0.0
        for i, label in enumerate(scoreable["plan1_brand"])
    ]
    scoreable["pred_brand_top3_codes"] = [
        "|".join(brand_classes[i] for i in row) for row in top3_order
    ]
    scoreable["pred_brand_top3_labels"] = [
        "|".join(top_brand_labels.get(brand_classes[i], OTHER_BRAND_LABEL) for i in row)
        for row in top3_order
    ]

    for idx, code in enumerate(brand_classes):
        safe_code = code.lower()
        scoreable[f"pred_brand_condprob_{safe_code}"] = brand_proba[:, idx]

    scoreable["pred_brand_switch_to_model_prob"] = deploy_switch_model.predict_proba(
        scoreable[switch_features]
    )[:, 1]
    scoreable["pred_brand_hybrid_code"] = np.where(
        scoreable["pred_brand_switch_to_model_prob"] >= best_threshold,
        scoreable["pred_brand_top1_code"],
        scoreable["plan1_brand"],
    )
    scoreable["pred_brand_hybrid_label"] = [
        top_brand_labels.get(code, OTHER_BRAND_LABEL)
        for code in scoreable["pred_brand_hybrid_code"]
    ]
    scoreable["pred_brand_is_model_override"] = (
        scoreable["pred_brand_switch_to_model_prob"] >= best_threshold
    ).astype(int)

    purchase_score_path = out_dir / "predicted_2026_main_purchase_from_2025.csv"
    if not purchase_score_path.exists():
        raise FileNotFoundError(
            "predicted_2026_main_purchase_from_2025.csv not found. Run score_2025_main_purchase_for_2026.py first."
        )
    purchase_scores = read_purchase_scores(purchase_score_path)
    scoreable = scoreable.merge(
        purchase_scores,
        on=["IDX", "YEAR"],
        how="left",
        validate="one_to_one",
    )
    scoreable["pred_main_purchase_2026"] = pd.to_numeric(
        scoreable["pred_main_purchase_2026"],
        errors="coerce",
    )

    brand_summary_rows: list[dict[str, Any]] = []
    for code in brand_classes:
        cond_col = f"pred_brand_condprob_{code.lower()}"
        expected = scoreable["pred_main_purchase_2026"] * scoreable[cond_col] * scoreable[WEIGHT_COL]
        brand_summary_rows.append(
            {
                "brand_code": code,
                "brand_label": top_brand_labels.get(code, OTHER_BRAND_LABEL),
                "weighted_mean_conditional_prob_if_purchase": weighted_mean(
                    scoreable[cond_col],
                    scoreable[WEIGHT_COL],
                ),
                "weighted_expected_buyers_2026": float(expected.sum()),
            }
        )
    brand_summary_df = pd.DataFrame(brand_summary_rows).sort_values(
        "weighted_expected_buyers_2026",
        ascending=False,
    )

    output_cols = [
        "IDX",
        "YEAR",
        "PANEL_Yes",
        "WT",
        "WT2",
        "scoreable_for_2026_brand_model",
        "scoreable_for_2026_model",
        "pred_main_purchase_2026",
        "score_band_5",
        "pred_brand_top1_code",
        "pred_brand_top1_label",
        "pred_brand_top1_conditional_prob",
        "pred_brand_plan1_conditional_prob",
        "pred_brand_switch_to_model_prob",
        "pred_brand_hybrid_code",
        "pred_brand_hybrid_label",
        "pred_brand_is_model_override",
        "pred_brand_top3_codes",
        "pred_brand_top3_labels",
    ] + [f"pred_brand_condprob_{code.lower()}" for code in brand_classes]
    output_cols += [c for c in ["Q1901", "Q190201", "Q191101", "plan1_brand", "plan2_brand", "Q01010101", "Q190202", "Q190210"] if c in scoreable.columns]
    score_output = scoreable[output_cols].copy()

    benchmark_test_2024 = metrics_df[metrics_df["split"] == "test_2024"].iloc[0]
    benchmark_test_2024 = {
        key: (value.item() if hasattr(value, "item") else value)
        for key, value in benchmark_test_2024.to_dict().items()
    }

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "target_definition": "Predict which brand a 2025 respondent would purchase in 2026, conditional on making a purchase.",
        "model_design": {
            "stage_1_purchase_model_input": "predicted_2026_main_purchase_from_2025.csv",
            "stage_2_brand_model_type": "OneHot + multinomial logistic regression on linked next-year purchaser rows",
            "benchmark_split": {
                "train_years": [2019, 2020, 2021, 2022],
                "valid_year": 2023,
                "test_year": 2024,
            },
            "hybrid_decision_rule": "Use Q190201 baseline by default; override with model prediction when switch_to_model_prob >= selected threshold.",
            "deployment_train_years": [2019, 2020, 2021, 2022, 2023],
            "deployment_validation_year": 2024,
            "score_year": 2025,
            "weight_variable_used": WEIGHT_COL,
        },
        "class_design": {
            "top_brand_count": TOP_BRAND_COUNT,
            "top_brand_codes": top_brand_codes,
            "top_brand_labels": top_brand_labels,
            "other_bucket_label": OTHER_BRAND_LABEL,
        },
        "features_used": features,
        "counts": {
            "eligible_brand_rows_2019_2024": int(len(eligible)),
            "rows_2025_scoreable": int(len(scoreable)),
        },
        "baseline_plan1_test_2024": baseline_test,
        "benchmark_test_2024": benchmark_test_2024,
        "hybrid_test_2024": hybrid_test,
        "selected_hybrid_threshold_on_valid_2023": best_threshold,
        "brand_expected_buyers_2026": brand_summary_df.to_dict(orient="records"),
    }

    spec = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "weight_variable_used": WEIGHT_COL,
        "selected_features": features,
        "top_brand_codes": top_brand_codes,
        "top_brand_labels": top_brand_labels,
        "notes": [
            "Brand model predicts purchase brand conditional on making a purchase in the next year.",
            "Unconditional expected buyers by brand are computed as purchase_probability x conditional_brand_probability x WT.",
            f"Brands outside the top {TOP_BRAND_COUNT} train-period purchase brands are grouped into OTHER.",
            "Final brand prediction is a hybrid: keep plan1 brand unless the switch model signals a likely correction.",
        ],
    }

    score_path = out_dir / "predicted_2026_brand_from_2025.csv"
    summary_path = out_dir / "predicted_2026_brand_from_2025_summary.json"
    spec_path = out_dir / "predicted_2026_brand_from_2025_spec.json"
    brand_summary_path = out_dir / "predicted_2026_brand_from_2025_brand_summary.csv"

    score_output.to_csv(score_path, index=False, encoding="utf-8-sig")
    brand_summary_df.to_csv(brand_summary_path, index=False, encoding="utf-8-sig")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "metrics_path": str(metrics_path),
                "score_path": str(score_path),
                "brand_summary_path": str(brand_summary_path),
                "summary_path": str(summary_path),
                "spec_path": str(spec_path),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
