from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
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
) -> dict[str, pd.DataFrame]:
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


def sample_tuning_train(train: pd.DataFrame, target_col: str, sample_size: int = 25000) -> pd.DataFrame:
    if len(train) <= sample_size:
        return train.copy()

    pos = train[train[target_col] == 1]
    neg = train[train[target_col] == 0]
    pos_n = int(sample_size * (len(pos) / len(train)))
    pos_n = max(1000, min(len(pos), pos_n))
    neg_n = sample_size - pos_n
    neg_n = min(len(neg), neg_n)

    sampled = pd.concat(
        [
            pos.sample(n=pos_n, random_state=RANDOM_SEED),
            neg.sample(n=neg_n, random_state=RANDOM_SEED),
        ],
        axis=0,
    ).sample(frac=1.0, random_state=RANDOM_SEED)
    return sampled


def random_params(rng: np.random.Generator) -> dict[str, Any]:
    return {
        "depth": int(rng.integers(4, 9)),
        "learning_rate": float(np.exp(rng.uniform(np.log(0.02), np.log(0.2)))),
        "l2_leaf_reg": float(np.exp(rng.uniform(np.log(1.0), np.log(30.0)))),
        "bagging_temperature": float(rng.uniform(0.0, 3.0)),
        "random_strength": float(rng.uniform(0.0, 3.0)),
        "rsm": float(rng.uniform(0.6, 1.0)),
        "min_data_in_leaf": int(rng.choice([1, 5, 10, 20, 30, 50])),
        "border_count": int(rng.choice([64, 128, 254])),
    }


def evaluate_pred(y_true: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    return {
        "roc_auc": float(roc_auc_score(y_true, pred)),
        "pr_auc": float(average_precision_score(y_true, pred)),
        "brier": float(brier_score_loss(y_true, pred)),
    }


def tune_one_task(
    task_name: str,
    ds: dict[str, Any],
    out_dir: Path,
    n_trials: int,
    optimize_metric: str,
) -> tuple[dict[str, Any], pd.DataFrame]:
    rng = np.random.default_rng(RANDOM_SEED)
    target_col = ds["target_col"]
    features = ds["features"]
    train = ds["train"]
    valid = ds["valid"]
    cat_features = list(range(len(features)))

    tune_train = sample_tuning_train(train, target_col=target_col, sample_size=25000)

    rows: list[dict[str, Any]] = []
    best_score = -1.0
    best_trial: dict[str, Any] | None = None

    for trial in range(1, n_trials + 1):
        p = random_params(rng)
        model = CatBoostClassifier(
            loss_function="Logloss",
            eval_metric="AUC",
            iterations=400,
            od_type="Iter",
            od_wait=40,
            auto_class_weights="Balanced",
            thread_count=-1,
            random_seed=RANDOM_SEED + trial,
            verbose=False,
            **p,
        )
        model.fit(
            tune_train[features],
            tune_train[target_col],
            eval_set=(valid[features], valid[target_col]),
            cat_features=cat_features,
            use_best_model=True,
        )

        pred_valid = model.predict_proba(valid[features])[:, 1]
        m = evaluate_pred(valid[target_col].to_numpy(), pred_valid)
        score = m[optimize_metric]
        rows.append({"task": task_name, "trial": trial, **p, **m, "score": float(score)})

        if score > best_score:
            best_score = score
            best_trial = {"trial": trial, **p, **m, "score": float(score)}

    if best_trial is None:
        raise RuntimeError(f"No best trial found for {task_name}.")

    trials_df = pd.DataFrame(rows).sort_values("score", ascending=False).reset_index(drop=True)
    trials_path = out_dir / f"catboost_tuning_trials_{task_name}.csv"
    trials_df.to_csv(trials_path, index=False, encoding="utf-8-sig")

    params_path = out_dir / f"catboost_best_params_{task_name}.json"
    params_path.write_text(json.dumps(best_trial, ensure_ascii=False, indent=2), encoding="utf-8")
    return best_trial, trials_df


def final_fit_and_eval(task_name: str, ds: dict[str, Any], best_params: dict[str, Any]) -> pd.DataFrame:
    target_col = ds["target_col"]
    features = ds["features"]
    train = ds["train"]
    valid = ds["valid"]
    test = ds["test"]
    cat_features = list(range(len(features)))

    params = {
        "depth": int(best_params["depth"]),
        "learning_rate": float(best_params["learning_rate"]),
        "l2_leaf_reg": float(best_params["l2_leaf_reg"]),
        "bagging_temperature": float(best_params["bagging_temperature"]),
        "random_strength": float(best_params["random_strength"]),
        "rsm": float(best_params["rsm"]),
        "min_data_in_leaf": int(best_params["min_data_in_leaf"]),
        "border_count": int(best_params["border_count"]),
    }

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

    rows = []
    for split_name, d in [("train", train), ("valid_2023", valid), ("test_2024", test)]:
        pred = model.predict_proba(d[features])[:, 1]
        m = evaluate_pred(d[target_col].to_numpy(), pred)
        rows.append(
            {
                "task": task_name,
                "model": "catboost_tuned",
                "split": split_name,
                "n": int(len(d)),
                "event_rate": float(d[target_col].mean()),
                **m,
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

    main_ds = prepare_splits(
        panel=panel,
        feature_cols=feature_cols,
        target_col="y_main",
        only_eligible=False,
    )
    luxury_ds = prepare_splits(
        panel=panel,
        feature_cols=feature_cols,
        target_col="y_luxury",
        only_eligible=True,
    )

    best_main, _ = tune_one_task(
        task_name="main_conversion_1y",
        ds=main_ds,
        out_dir=out_dir,
        n_trials=12,
        optimize_metric="pr_auc",
    )
    best_lux, _ = tune_one_task(
        task_name="luxury_conversion_1y",
        ds=luxury_ds,
        out_dir=out_dir,
        n_trials=12,
        optimize_metric="pr_auc",
    )

    tuned_main_metrics = final_fit_and_eval("main_conversion_1y", main_ds, best_main)
    tuned_lux_metrics = final_fit_and_eval("luxury_conversion_1y", luxury_ds, best_lux)
    tuned_metrics = pd.concat([tuned_main_metrics, tuned_lux_metrics], ignore_index=True)
    tuned_metrics_path = out_dir / "model_benchmark_oot_tuned_metrics.csv"
    tuned_metrics.to_csv(tuned_metrics_path, index=False, encoding="utf-8-sig")

    # Compare with untuned benchmark
    baseline_path = out_dir / "model_benchmark_oot_metrics.csv"
    compare_rows: list[dict[str, Any]] = []
    if baseline_path.exists():
        base_df = pd.read_csv(baseline_path, encoding="utf-8-sig")
        for task in ["main_conversion_1y", "luxury_conversion_1y"]:
            b = base_df[
                (base_df["task"] == task)
                & (base_df["model"] == "catboost")
                & (base_df["split"] == "test_2024")
            ]
            t = tuned_metrics[
                (tuned_metrics["task"] == task)
                & (tuned_metrics["model"] == "catboost_tuned")
                & (tuned_metrics["split"] == "test_2024")
            ]
            if b.empty or t.empty:
                continue
            b = b.iloc[0]
            t = t.iloc[0]
            compare_rows.append(
                {
                    "task": task,
                    "baseline_model": "catboost",
                    "tuned_model": "catboost_tuned",
                    "baseline_roc_auc": float(b["roc_auc"]),
                    "tuned_roc_auc": float(t["roc_auc"]),
                    "delta_roc_auc": float(t["roc_auc"] - b["roc_auc"]),
                    "baseline_pr_auc": float(b["pr_auc"]),
                    "tuned_pr_auc": float(t["pr_auc"]),
                    "delta_pr_auc": float(t["pr_auc"] - b["pr_auc"]),
                    "baseline_brier": float(b["brier"]),
                    "tuned_brier": float(t["brier"]),
                    "delta_brier": float(t["brier"] - b["brier"]),
                }
            )

    compare_df = pd.DataFrame(compare_rows)
    compare_path = out_dir / "model_benchmark_oot_tuned_comparison.csv"
    compare_df.to_csv(compare_path, index=False, encoding="utf-8-sig")

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "panel_rows": int(len(panel)),
        "splits": {
            "main_train": int(len(main_ds["train"])),
            "main_valid_2023": int(len(main_ds["valid"])),
            "main_test_2024": int(len(main_ds["test"])),
            "luxury_train": int(len(luxury_ds["train"])),
            "luxury_valid_2023": int(len(luxury_ds["valid"])),
            "luxury_test_2024": int(len(luxury_ds["test"])),
        },
        "best_trials": {
            "main_conversion_1y": best_main,
            "luxury_conversion_1y": best_lux,
        },
        "outputs": {
            "tuned_metrics": str(tuned_metrics_path.resolve()),
            "tuned_vs_baseline_comparison": str(compare_path.resolve()),
            "main_trials": str((out_dir / "catboost_tuning_trials_main_conversion_1y.csv").resolve()),
            "luxury_trials": str((out_dir / "catboost_tuning_trials_luxury_conversion_1y.csv").resolve()),
        },
    }
    summary_path = out_dir / "model_benchmark_oot_tuned_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
