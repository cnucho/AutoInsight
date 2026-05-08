from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.linear_model import LogisticRegression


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
        "WT",
        "WT2",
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
    base = (
        df.sort_values(["IDX", "YEAR"])
        .drop_duplicates(["IDX", "YEAR"], keep="first")
        .copy()
    )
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

    return {
        "features": features,
        "target_col": target_col,
        "train": train,
        "valid": valid,
        "test": test,
    }


def fit_calibrated_catboost(ds: dict[str, Any], params: dict[str, Any]) -> pd.DataFrame:
    features = ds["features"]
    target_col = ds["target_col"]
    train = ds["train"]
    valid = ds["valid"]
    test = ds["test"]
    cat_features = list(range(len(features)))

    model = CatBoostClassifier(
        loss_function="Logloss",
        eval_metric="AUC",
        iterations=1200,
        od_type="Iter",
        od_wait=80,
        auto_class_weights="Balanced",
        thread_count=-1,
        random_seed=RANDOM_SEED,
        verbose=False,
        **params,
    )
    model.fit(
        train[features],
        train[target_col],
        eval_set=(valid[features], valid[target_col]),
        cat_features=cat_features,
        use_best_model=True,
    )

    raw_valid = model.predict(valid[features], prediction_type="RawFormulaVal")
    raw_test = model.predict(test[features], prediction_type="RawFormulaVal")

    calibrator = LogisticRegression(solver="lbfgs", max_iter=1000)
    calibrator.fit(np.asarray(raw_valid).reshape(-1, 1), valid[target_col].to_numpy())
    p_test = calibrator.predict_proba(np.asarray(raw_test).reshape(-1, 1))[:, 1]

    out = test[["IDX", "YEAR", target_col]].copy()
    out = out.rename(columns={target_col: "y_true"})
    out["score"] = p_test
    return out


def targeting_table(
    scored_df: pd.DataFrame,
    task_name: str,
    coverages: list[float],
) -> pd.DataFrame:
    d = scored_df.sort_values("score", ascending=False).reset_index(drop=True).copy()
    n_total = len(d)
    total_pos = int(d["y_true"].sum())
    base_rate = float(d["y_true"].mean())

    rows = []
    for cov in coverages:
        k = int(np.ceil(n_total * cov))
        k = max(1, min(n_total, k))
        top = d.iloc[:k].copy()

        n_pos = int(top["y_true"].sum())
        precision = float(top["y_true"].mean())
        capture_rate = float(n_pos / total_pos) if total_pos > 0 else float("nan")
        lift = float(precision / base_rate) if base_rate > 0 else float("nan")
        threshold = float(top["score"].iloc[-1])

        rows.append(
            {
                "task": task_name,
                "coverage_pct": int(round(cov * 100)),
                "n_total_test": int(n_total),
                "n_targeted": int(k),
                "base_event_rate": float(base_rate),
                "precision_in_target": precision,
                "lift_vs_base": lift,
                "captured_events": int(n_pos),
                "capture_rate": capture_rate,
                "score_threshold": threshold,
                "expected_events": float(k * precision),
            }
        )
    return pd.DataFrame(rows)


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
        raise FileNotFoundError("Best params not found. Run tune_catboost_oot.py first.")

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

    main_ds = prepare_splits(panel, feature_cols, "y_main", only_eligible=False)
    lux_ds = prepare_splits(panel, feature_cols, "y_luxury", only_eligible=True)

    main_params = load_best_params(main_param_path)
    lux_params = load_best_params(lux_param_path)

    scored_main = fit_calibrated_catboost(main_ds, main_params)
    scored_lux = fit_calibrated_catboost(lux_ds, lux_params)

    scored_main_path = out_dir / "scored_test2024_main_conversion.csv"
    scored_lux_path = out_dir / "scored_test2024_luxury_conversion.csv"
    scored_main.to_csv(scored_main_path, index=False, encoding="utf-8-sig")
    scored_lux.to_csv(scored_lux_path, index=False, encoding="utf-8-sig")

    coverages = [0.10, 0.20, 0.30, 0.40, 0.50]
    main_table = targeting_table(scored_main, "main_conversion_1y", coverages)
    lux_table = targeting_table(scored_lux, "luxury_conversion_1y", coverages)
    combined = pd.concat([main_table, lux_table], ignore_index=True)
    table_path = out_dir / "operating_targeting_table_test2024.csv"
    combined.to_csv(table_path, index=False, encoding="utf-8-sig")

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "coverages_pct": [10, 20, 30, 40, 50],
        "outputs": {
            "targeting_table": str(table_path.resolve()),
            "scored_main_test2024": str(scored_main_path.resolve()),
            "scored_luxury_test2024": str(scored_lux_path.resolve()),
        },
    }
    summary_path = out_dir / "operating_targeting_table_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
