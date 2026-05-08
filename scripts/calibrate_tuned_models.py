from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score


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
    panel["y_luxury"] = (
        (panel["B_next1"] == 1) & (panel["luxury_next1"] == 2)
    ).astype(int)
    panel["luxury_task_eligible"] = panel["luxury_next1"].isin([1, 2])
    return panel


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
        "train": train,
        "valid": valid,
        "test": test,
        "target_col": target_col,
    }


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


def expected_calibration_error(y_true: np.ndarray, pred: np.ndarray, n_bins: int = 10) -> float:
    pred = np.clip(pred, 1e-6, 1 - 1e-6)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        left, right = bins[i], bins[i + 1]
        if i == n_bins - 1:
            m = (pred >= left) & (pred <= right)
        else:
            m = (pred >= left) & (pred < right)
        if not np.any(m):
            continue
        conf = float(pred[m].mean())
        acc = float(y_true[m].mean())
        w = float(m.mean())
        ece += w * abs(acc - conf)
    return float(ece)


def evaluate(y_true: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    p = np.clip(pred, 1e-6, 1 - 1e-6)
    return {
        "roc_auc": float(roc_auc_score(y_true, p)),
        "pr_auc": float(average_precision_score(y_true, p)),
        "brier": float(brier_score_loss(y_true, p)),
        "logloss": float(log_loss(y_true, p)),
        "ece10": expected_calibration_error(y_true, p, n_bins=10),
    }


def fit_and_calibrate(
    task_name: str,
    ds: dict[str, Any],
    params: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    features = ds["features"]
    train = ds["train"]
    valid = ds["valid"]
    test = ds["test"]
    target_col = ds["target_col"]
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

    # Raw model probabilities and scores
    p_valid = model.predict_proba(valid[features])[:, 1]
    p_test = model.predict_proba(test[features])[:, 1]
    raw_valid = model.predict(valid[features], prediction_type="RawFormulaVal")
    raw_test = model.predict(test[features], prediction_type="RawFormulaVal")

    y_valid = valid[target_col].to_numpy()
    y_test = test[target_col].to_numpy()

    # Platt scaling on validation logits
    platt = LogisticRegression(solver="lbfgs", max_iter=1000)
    platt.fit(np.asarray(raw_valid).reshape(-1, 1), y_valid)
    p_valid_platt = platt.predict_proba(np.asarray(raw_valid).reshape(-1, 1))[:, 1]
    p_test_platt = platt.predict_proba(np.asarray(raw_test).reshape(-1, 1))[:, 1]

    # Isotonic calibration on validation probabilities
    iso = IsotonicRegression(out_of_bounds="clip")
    iso.fit(p_valid, y_valid)
    p_valid_iso = np.asarray(iso.transform(p_valid))
    p_test_iso = np.asarray(iso.transform(p_test))

    rows = []
    preds = {
        "uncalibrated": {"valid_2023": p_valid, "test_2024": p_test},
        "platt": {"valid_2023": p_valid_platt, "test_2024": p_test_platt},
        "isotonic": {"valid_2023": p_valid_iso, "test_2024": p_test_iso},
    }

    for method, split_map in preds.items():
        for split_name, pred in split_map.items():
            y = y_valid if split_name == "valid_2023" else y_test
            m = evaluate(y, pred)
            rows.append(
                {
                    "task": task_name,
                    "method": method,
                    "split": split_name,
                    "n": int(len(y)),
                    "event_rate": float(y.mean()),
                    **m,
                }
            )

    metrics_df = pd.DataFrame(rows)

    # Reliability bins on test
    rel_rows = []
    for method, pred in {
        "uncalibrated": p_test,
        "platt": p_test_platt,
        "isotonic": p_test_iso,
    }.items():
        bins = pd.qcut(pred, q=10, labels=False, duplicates="drop")
        rel = (
            pd.DataFrame({"y": y_test, "pred": pred, "bin": bins})
            .groupby("bin", as_index=False)
            .agg(
                n=("y", "size"),
                mean_pred=("pred", "mean"),
                event_rate=("y", "mean"),
            )
        )
        rel["task"] = task_name
        rel["method"] = method
        rel_rows.append(rel)

    reliability_df = pd.concat(rel_rows, ignore_index=True)
    return metrics_df, reliability_df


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
        raise FileNotFoundError("Best-params JSON files are required. Run tune_catboost_oot.py first.")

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

    m_metrics, m_rel = fit_and_calibrate("main_conversion_1y", main_ds, main_params)
    l_metrics, l_rel = fit_and_calibrate("luxury_conversion_1y", lux_ds, lux_params)

    metrics_df = pd.concat([m_metrics, l_metrics], ignore_index=True)
    reliability_df = pd.concat([m_rel, l_rel], ignore_index=True)

    metrics_path = out_dir / "model_benchmark_oot_calibrated_metrics.csv"
    reliability_path = out_dir / "model_benchmark_oot_calibration_reliability.csv"
    metrics_df.to_csv(metrics_path, index=False, encoding="utf-8-sig")
    reliability_df.to_csv(reliability_path, index=False, encoding="utf-8-sig")

    # Test comparison vs uncalibrated
    comp_rows = []
    for task in ["main_conversion_1y", "luxury_conversion_1y"]:
        t = metrics_df[(metrics_df["task"] == task) & (metrics_df["split"] == "test_2024")]
        if t.empty:
            continue
        base = t[t["method"] == "uncalibrated"].iloc[0]
        for method in ["platt", "isotonic"]:
            row = t[t["method"] == method]
            if row.empty:
                continue
            row = row.iloc[0]
            comp_rows.append(
                {
                    "task": task,
                    "method": method,
                    "delta_roc_auc": float(row["roc_auc"] - base["roc_auc"]),
                    "delta_pr_auc": float(row["pr_auc"] - base["pr_auc"]),
                    "delta_brier": float(row["brier"] - base["brier"]),
                    "delta_logloss": float(row["logloss"] - base["logloss"]),
                    "delta_ece10": float(row["ece10"] - base["ece10"]),
                }
            )
    comp_df = pd.DataFrame(comp_rows)
    comp_path = out_dir / "model_benchmark_oot_calibrated_comparison.csv"
    comp_df.to_csv(comp_path, index=False, encoding="utf-8-sig")

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "outputs": {
            "calibrated_metrics": str(metrics_path.resolve()),
            "calibrated_comparison": str(comp_path.resolve()),
            "calibration_reliability": str(reliability_path.resolve()),
        },
        "tasks": ["main_conversion_1y", "luxury_conversion_1y"],
    }
    summary_path = out_dir / "model_benchmark_oot_calibrated_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
