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


def load_panel_for_1y_target(csv_path: Path) -> pd.DataFrame:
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
    ]
    headers = pd.read_csv(csv_path, encoding="utf-8-sig", nrows=0).columns.tolist()
    usecols = [c for c in usecols if c in headers]

    df = pd.read_csv(csv_path, encoding="utf-8-sig", usecols=usecols, low_memory=False)
    for c in usecols:
        if c == "IDX":
            continue
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["YEAR"] = df["YEAR"].astype("Int64")

    # Build Y+1 target from B
    # B column is not loaded yet intentionally to keep feature list separate; load minimal next target separately
    target_cols = ["IDX", "YEAR", "B"]
    tdf = pd.read_csv(csv_path, encoding="utf-8-sig", usecols=[c for c in target_cols if c in headers], low_memory=False)
    tdf["YEAR"] = pd.to_numeric(tdf["YEAR"], errors="coerce").astype("Int64")
    tdf["B"] = pd.to_numeric(tdf["B"], errors="coerce")

    base = (
        df.sort_values(["IDX", "YEAR"])
        .drop_duplicates(["IDX", "YEAR"], keep="first")
        .copy()
    )
    nxt = (
        tdf.sort_values(["IDX", "YEAR"])
        .drop_duplicates(["IDX", "YEAR"], keep="first")[["IDX", "YEAR", "B"]]
        .copy()
    )
    nxt["YEAR"] = nxt["YEAR"] - 1
    nxt = nxt.rename(columns={"B": "B_next1"})

    panel = base.merge(nxt, on=["IDX", "YEAR"], how="inner")
    panel = panel[panel["Q1901"].isin([1, 2, 3])].copy()
    panel = panel[panel["B_next1"].isin([1, 3])].copy()
    panel["y"] = (panel["B_next1"] == 1).astype(int)

    # Use years with realized Y+1 target
    panel = panel[panel["YEAR"].between(2019, 2024)]
    return panel


def build_pipeline() -> Pipeline:
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "onehot",
                OneHotEncoder(handle_unknown="ignore", sparse_output=True),
            ),
        ]
    )
    preprocessor = ColumnTransformer(
        transformers=[("cat", categorical_transformer, slice(0, None))]
    )
    model = LogisticRegression(
        max_iter=2000,
        solver="saga",
        penalty="l2",
        C=1.0,
        n_jobs=1,
    )
    return Pipeline(steps=[("prep", preprocessor), ("model", model)])


def evaluate_sets(panel: pd.DataFrame, feature_sets: dict[str, list[str]]) -> pd.DataFrame:
    train = panel[panel["YEAR"].between(2019, 2022)].copy()
    valid = panel[panel["YEAR"] == 2023].copy()
    test = panel[panel["YEAR"] == 2024].copy()

    rows: list[dict[str, Any]] = []

    for name, features in feature_sets.items():
        feats = [c for c in features if c in panel.columns]
        if not feats:
            continue

        # Drop features that are entirely missing in training split.
        feats = [c for c in feats if train[c].notna().any()]
        if not feats:
            continue

        pipe = build_pipeline()
        pipe.fit(train[feats], train["y"])

        for split_name, d in [("train", train), ("valid_2023", valid), ("test_2024", test)]:
            pred = pipe.predict_proba(d[feats])[:, 1]
            rows.append(
                {
                    "feature_set": name,
                    "split": split_name,
                    "n": int(len(d)),
                    "event_rate": float(d["y"].mean()),
                    "roc_auc": float(roc_auc_score(d["y"], pred)),
                    "pr_auc": float(average_precision_score(d["y"], pred)),
                    "brier": float(brier_score_loss(d["y"], pred)),
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    base_dir = Path.cwd()
    csv_path = base_dir / "auto.csv"
    if not csv_path.exists():
        raise FileNotFoundError("auto.csv not found.")

    out_dir = base_dir / "parsed_output" / "modeling_assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    panel = load_panel_for_1y_target(csv_path)

    feature_sets = {
        "S1_intent_min": ["Q1901"],
        "S2_intent_extended": [
            "Q1901",
            "Q190208",
            "Q190210",
            "Q191108",
            "Q191110",
            "Q190202",
            "Q191102",
            "Q190204",
            "Q191104",
        ],
        "S3_intent_plus_profile": [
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
        ],
    }

    metrics_df = evaluate_sets(panel, feature_sets)
    metrics_path = out_dir / "feature_uplift_oot_metrics.csv"
    metrics_df.to_csv(metrics_path, index=False, encoding="utf-8-sig")

    # uplift summary on test split
    test_df = metrics_df[metrics_df["split"] == "test_2024"].copy()
    test_df = test_df.set_index("feature_set")
    base_auc = float(test_df.loc["S1_intent_min", "roc_auc"])
    base_pr = float(test_df.loc["S1_intent_min", "pr_auc"])
    base_brier = float(test_df.loc["S1_intent_min", "brier"])

    uplift = {}
    for fs in ["S2_intent_extended", "S3_intent_plus_profile"]:
        if fs not in test_df.index:
            continue
        uplift[fs] = {
            "delta_roc_auc_vs_S1": float(test_df.loc[fs, "roc_auc"] - base_auc),
            "delta_pr_auc_vs_S1": float(test_df.loc[fs, "pr_auc"] - base_pr),
            "delta_brier_vs_S1": float(test_df.loc[fs, "brier"] - base_brier),
        }

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "panel_rows": int(len(panel)),
        "splits": {
            "train": int((panel["YEAR"].between(2019, 2022)).sum()),
            "valid_2023": int((panel["YEAR"] == 2023).sum()),
            "test_2024": int((panel["YEAR"] == 2024).sum()),
        },
        "test_2024_uplift_vs_S1": uplift,
        "metrics_file": str(metrics_path.resolve()),
    }

    summary_path = out_dir / "feature_uplift_oot_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
