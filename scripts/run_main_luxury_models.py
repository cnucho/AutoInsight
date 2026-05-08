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
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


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

    # Luxury task uses respondents with explicit luxury/public next-year label.
    panel["luxury_task_eligible"] = panel["luxury_next1"].isin([1, 2])

    return panel


def build_sklearn_pipeline(model_name: str):
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
        ]
    )
    preprocessor = ColumnTransformer(
        transformers=[("cat", categorical_transformer, slice(0, None))]
    )

    if model_name == "logistic":
        estimator = LogisticRegression(
            max_iter=2000,
            solver="saga",
            penalty="l2",
            C=1.0,
            class_weight="balanced",
            n_jobs=1,
        )
    elif model_name == "lightgbm":
        from lightgbm import LGBMClassifier

        estimator = LGBMClassifier(
            n_estimators=500,
            learning_rate=0.05,
            num_leaves=63,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=42,
            class_weight="balanced",
            n_jobs=1,
            verbose=-1,
        )
    else:
        raise ValueError(f"Unsupported sklearn-style model: {model_name}")

    return Pipeline(steps=[("prep", preprocessor), ("model", estimator)])


def evaluate_predictions(y_true: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    return {
        "roc_auc": float(roc_auc_score(y_true, pred)),
        "pr_auc": float(average_precision_score(y_true, pred)),
        "brier": float(brier_score_loss(y_true, pred)),
    }


def run_task(
    panel: pd.DataFrame,
    target_col: str,
    feature_cols: list[str],
    task_name: str,
    only_eligible: bool = False,
) -> tuple[pd.DataFrame, list[str]]:
    work = panel.copy()
    if only_eligible:
        work = work[work["luxury_task_eligible"] == True].copy()

    train = work[work["YEAR"].between(2019, 2022)].copy()
    valid = work[work["YEAR"] == 2023].copy()
    test = work[work["YEAR"] == 2024].copy()

    features = [c for c in feature_cols if c in work.columns and train[c].notna().any()]

    rows: list[dict[str, Any]] = []
    failed_models: list[str] = []

    # Logistic + LightGBM via sklearn pipeline
    for model_name in ["logistic", "lightgbm"]:
        try:
            pipe = build_sklearn_pipeline(model_name)
            pipe.fit(train[features], train[target_col])
            for split_name, d in [("train", train), ("valid_2023", valid), ("test_2024", test)]:
                pred = pipe.predict_proba(d[features])[:, 1]
                m = evaluate_predictions(d[target_col].to_numpy(), pred)
                rows.append(
                    {
                        "task": task_name,
                        "model": model_name,
                        "split": split_name,
                        "n": int(len(d)),
                        "event_rate": float(d[target_col].mean()),
                        **m,
                    }
                )
        except Exception:
            failed_models.append(model_name)

    # CatBoost with raw categorical input
    try:
        from catboost import CatBoostClassifier

        X_train = train[features].copy().fillna(-999).astype(str)
        X_valid = valid[features].copy().fillna(-999).astype(str)
        X_test = test[features].copy().fillna(-999).astype(str)
        cat_features = list(range(len(features)))

        model = CatBoostClassifier(
            loss_function="Logloss",
            eval_metric="AUC",
            iterations=600,
            learning_rate=0.05,
            depth=6,
            random_seed=42,
            verbose=False,
            auto_class_weights="Balanced",
        )
        model.fit(X_train, train[target_col], cat_features=cat_features)

        for split_name, X, y in [
            ("train", X_train, train[target_col]),
            ("valid_2023", X_valid, valid[target_col]),
            ("test_2024", X_test, test[target_col]),
        ]:
            pred = model.predict_proba(X)[:, 1]
            m = evaluate_predictions(y.to_numpy(), pred)
            rows.append(
                {
                    "task": task_name,
                    "model": "catboost",
                    "split": split_name,
                    "n": int(len(X)),
                    "event_rate": float(y.mean()),
                    **m,
                }
            )
    except Exception:
        failed_models.append("catboost")

    return pd.DataFrame(rows), failed_models


def main() -> None:
    base_dir = Path.cwd()
    csv_path = base_dir / "auto.csv"
    if not csv_path.exists():
        raise FileNotFoundError("auto.csv not found.")

    out_dir = base_dir / "parsed_output" / "modeling_assets"
    out_dir.mkdir(parents=True, exist_ok=True)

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

    main_df, main_failed = run_task(
        panel=panel,
        target_col="y_main",
        feature_cols=feature_cols,
        task_name="main_conversion_1y",
        only_eligible=False,
    )
    luxury_df, luxury_failed = run_task(
        panel=panel,
        target_col="y_luxury",
        feature_cols=feature_cols,
        task_name="luxury_conversion_1y",
        only_eligible=True,
    )

    metrics_df = pd.concat([main_df, luxury_df], ignore_index=True)
    metrics_path = out_dir / "model_benchmark_oot_metrics.csv"
    metrics_df.to_csv(metrics_path, index=False, encoding="utf-8-sig")

    # Best model on test by ROC-AUC and PR-AUC
    summary_rows: list[dict[str, Any]] = []
    for task in metrics_df["task"].dropna().unique():
        test_df = metrics_df[(metrics_df["task"] == task) & (metrics_df["split"] == "test_2024")].copy()
        if test_df.empty:
            continue
        best_auc = test_df.sort_values("roc_auc", ascending=False).iloc[0]
        best_pr = test_df.sort_values("pr_auc", ascending=False).iloc[0]
        summary_rows.append(
            {
                "task": task,
                "best_model_by_roc_auc": best_auc["model"],
                "best_roc_auc": float(best_auc["roc_auc"]),
                "best_model_by_pr_auc": best_pr["model"],
                "best_pr_auc": float(best_pr["pr_auc"]),
            }
        )

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "panel_rows": int(len(panel)),
        "luxury_eligible_rows": int(panel["luxury_task_eligible"].sum()),
        "splits": {
            "train": int((panel["YEAR"].between(2019, 2022)).sum()),
            "valid_2023": int((panel["YEAR"] == 2023).sum()),
            "test_2024": int((panel["YEAR"] == 2024).sum()),
        },
        "failed_models": {
            "main_conversion_1y": sorted(set(main_failed)),
            "luxury_conversion_1y": sorted(set(luxury_failed)),
        },
        "best_models_on_test_2024": summary_rows,
        "metrics_file": str(metrics_path.resolve()),
    }

    summary_path = out_dir / "model_benchmark_oot_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
