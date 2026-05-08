from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


RANDOM_SEED = 42


def load_base_panel(csv_path: Path) -> pd.DataFrame:
    usecols = [
        "IDX",
        "YEAR",
        "Q1901",
        "Q190208",
        "Q190210",
        "Q191108",
        "Q191110",
        "Q190202",
        "Q191102",
        "Q190204",
        "Q191104",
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
        "DQ6_1",
        "DQ6_2",
        "DQ6_3",
        "DQ6_4",
        "DQ7_1",
        "DQ7_2",
        "DQ7_3",
        "DQ7_4",
        "B",
        "Q01010110",
    ]
    headers = pd.read_csv(csv_path, encoding="utf-8-sig", nrows=0).columns.tolist()
    usecols = [c for c in usecols if c in headers]
    df = pd.read_csv(csv_path, encoding="utf-8-sig", usecols=usecols, low_memory=False)
    for c in usecols:
        if c == "IDX":
            continue
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["YEAR"] = df["YEAR"].astype("Int64")
    return df


def make_targets(df: pd.DataFrame) -> pd.DataFrame:
    base = df.sort_values(["IDX", "YEAR"]).drop_duplicates(["IDX", "YEAR"], keep="first").copy()
    nxt = base[["IDX", "YEAR", "B", "Q01010110"]].copy()
    nxt["YEAR"] = nxt["YEAR"] - 1
    nxt = nxt.rename(columns={"B": "B_next1", "Q01010110": "luxury_next1"})

    panel = base.merge(nxt, on=["IDX", "YEAR"], how="inner")
    panel = panel[panel["YEAR"].between(2019, 2024)].copy()
    panel = panel[panel["Q1901"].isin([1, 2, 3])].copy()
    panel = panel[panel["B_next1"].isin([1, 3])].copy()
    panel["y_main"] = (panel["B_next1"] == 1).astype(int)
    panel["y_luxury"] = ((panel["B_next1"] == 1) & (panel["luxury_next1"] == 2)).astype(int)
    panel["luxury_task_eligible"] = panel["luxury_next1"].isin([1, 2])
    return panel


def load_best_params(path: Path) -> dict[str, Any]:
    d = json.loads(path.read_text(encoding="utf-8"))
    return {
        "depth": int(d["depth"]),
        "learning_rate": float(d["learning_rate"]),
        "l2_leaf_reg": float(d["l2_leaf_reg"]),
        "bagging_temperature": float(d["bagging_temperature"]),
        "random_strength": float(d["random_strength"]),
        "rsm": float(d["rsm"]),
        "min_data_in_leaf": int(d["min_data_in_leaf"]),
        "border_count": int(d["border_count"]),
    }


def prepare_splits(
    panel: pd.DataFrame,
    feature_cols: list[str],
    target_col: str,
    only_eligible: bool,
) -> dict[str, Any]:
    work = panel.copy()
    if only_eligible:
        work = work[work["luxury_task_eligible"] == True].copy()

    train = work[work["YEAR"].between(2019, 2022)].copy()
    valid = work[work["YEAR"] == 2023].copy()
    test = work[work["YEAR"] == 2024].copy()

    features = [c for c in feature_cols if c in work.columns and train[c].notna().any()]
    for d in [train, valid, test]:
        for c in features:
            d[c] = d[c].fillna(-999).astype(str)

    return {"features": features, "train": train, "valid": valid, "test": test, "target_col": target_col}


def fit_model(train: pd.DataFrame, valid: pd.DataFrame, features: list[str], y_col: str, params: dict[str, Any], seed_offset: int = 0):
    model = CatBoostClassifier(
        loss_function="Logloss",
        eval_metric="AUC",
        iterations=900,
        od_type="Iter",
        od_wait=60,
        auto_class_weights="Balanced",
        random_seed=RANDOM_SEED + seed_offset,
        thread_count=-1,
        verbose=False,
        **params,
    )
    model.fit(
        train[features],
        train[y_col],
        eval_set=(valid[features], valid[y_col]),
        cat_features=list(range(len(features))),
        use_best_model=True,
    )
    return model


def get_importance_ranking(ds: dict[str, Any], params: dict[str, Any]) -> list[str]:
    model = fit_model(ds["train"], ds["valid"], ds["features"], ds["target_col"], params, seed_offset=11)
    imp = model.get_feature_importance(type="FeatureImportance")
    ranking = (
        pd.DataFrame({"feature": ds["features"], "importance": imp})
        .sort_values("importance", ascending=False)["feature"]
        .tolist()
    )
    return ranking


def evaluate_with_platt(
    ds: dict[str, Any],
    params: dict[str, Any],
    selected_features: list[str],
    seed_offset: int = 0,
) -> dict[str, float]:
    model = fit_model(ds["train"], ds["valid"], selected_features, ds["target_col"], params, seed_offset=seed_offset)

    raw_valid = model.predict(ds["valid"][selected_features], prediction_type="RawFormulaVal")
    raw_test = model.predict(ds["test"][selected_features], prediction_type="RawFormulaVal")
    y_valid = ds["valid"][ds["target_col"]].to_numpy()
    y_test = ds["test"][ds["target_col"]].to_numpy()

    platt = LogisticRegression(solver="lbfgs", max_iter=1000)
    platt.fit(np.asarray(raw_valid).reshape(-1, 1), y_valid)
    p_test = platt.predict_proba(np.asarray(raw_test).reshape(-1, 1))[:, 1]

    return {
        "roc_auc": float(roc_auc_score(y_test, p_test)),
        "pr_auc": float(average_precision_score(y_test, p_test)),
        "brier": float(brier_score_loss(y_test, p_test)),
    }


def build_feature_set(mandatory: list[str], ranking: list[str], k: int) -> list[str]:
    out = []
    for c in mandatory:
        if c in ranking and c not in out:
            out.append(c)
    for c in ranking:
        if c not in out:
            out.append(c)
        if len(out) >= k:
            break
    return out[:k]


def run_task(
    task_name: str,
    ds: dict[str, Any],
    params: dict[str, Any],
    mandatory: list[str],
    ks: list[int],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    ranking = get_importance_ranking(ds, params)
    rows = []
    set_map: dict[str, list[str]] = {}

    for i, k in enumerate(ks, start=1):
        k = min(k, len(ranking))
        selected = build_feature_set(mandatory, ranking, k)
        metrics = evaluate_with_platt(ds, params, selected, seed_offset=100 + i)
        rows.append(
            {
                "task": task_name,
                "k_features": len(selected),
                **metrics,
            }
        )
        set_map[str(len(selected))] = selected

    df = pd.DataFrame(rows).sort_values("k_features").reset_index(drop=True)
    best_pr = float(df["pr_auc"].max())
    best_roc = float(df["roc_auc"].max())

    # smallest set that keeps PR-AUC within 0.003 of best
    cand = df[(best_pr - df["pr_auc"]) <= 0.003].sort_values("k_features")
    if cand.empty:
        cand = df.sort_values(["pr_auc", "roc_auc"], ascending=False).head(1)
    rec = cand.iloc[0]

    summary = {
        "task": task_name,
        "best_pr_auc": best_pr,
        "best_roc_auc": best_roc,
        "recommended_k": int(rec["k_features"]),
        "recommended_metrics": {
            "roc_auc": float(rec["roc_auc"]),
            "pr_auc": float(rec["pr_auc"]),
            "brier": float(rec["brier"]),
        },
        "selected_features": set_map[str(int(rec["k_features"]))],
        "all_feature_sets": set_map,
    }
    return df, summary


def main() -> None:
    base_dir = Path.cwd()
    out_dir = base_dir / "parsed_output" / "modeling_assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_path = base_dir / "auto.csv"
    if not csv_path.exists():
        raise FileNotFoundError("auto.csv not found.")

    main_param_path = out_dir / "catboost_best_params_main_conversion_1y.json"
    lux_param_path = out_dir / "catboost_best_params_luxury_conversion_1y.json"
    if not main_param_path.exists() or not lux_param_path.exists():
        raise FileNotFoundError("Best params JSON not found. Run tune_catboost_oot.py first.")

    raw = load_base_panel(csv_path)
    panel = make_targets(raw)

    feature_cols = [
        "Q1901",
        "Q190208",
        "Q190210",
        "Q191108",
        "Q191110",
        "Q190202",
        "Q191102",
        "Q190204",
        "Q191104",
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
        "DQ6_1",
        "DQ6_2",
        "DQ6_3",
        "DQ6_4",
        "DQ7_1",
        "DQ7_2",
        "DQ7_3",
        "DQ7_4",
    ]

    ks = [4, 6, 8, 10, 12, 15, 20, 30]

    main_ds = prepare_splits(panel, feature_cols, "y_main", only_eligible=False)
    lux_ds = prepare_splits(panel, feature_cols, "y_luxury", only_eligible=True)
    main_params = load_best_params(main_param_path)
    lux_params = load_best_params(lux_param_path)

    main_df, main_summary = run_task(
        task_name="main_conversion_1y",
        ds=main_ds,
        params=main_params,
        mandatory=["Q1901"],
        ks=ks,
    )
    lux_df, lux_summary = run_task(
        task_name="luxury_conversion_1y",
        ds=lux_ds,
        params=lux_params,
        mandatory=["Q1901", "Q190210", "Q191110"],
        ks=ks,
    )

    tradeoff_df = pd.concat([main_df, lux_df], ignore_index=True)
    tradeoff_path = out_dir / "minimal_feature_tradeoff.csv"
    tradeoff_df.to_csv(tradeoff_path, index=False, encoding="utf-8-sig")

    recommendation = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "method": "CatBoost tuned + Platt calibrated, choose smallest k within PR-AUC delta <= 0.003 from best",
        "recommendations": {
            "main_conversion_1y": main_summary,
            "luxury_conversion_1y": lux_summary,
        },
        "output_tradeoff_csv": str(tradeoff_path.resolve()),
    }
    rec_path = out_dir / "minimal_feature_recommendation.json"
    rec_path.write_text(json.dumps(recommendation, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(recommendation, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
