from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


RANDOM_SEED = 42
RARE_THRESHOLD = 100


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


def _bucket_recency(value: float) -> str:
    if pd.isna(value):
        return "unknown"
    if value >= 90:
        return "first_observed"
    if value <= 1:
        return "1y_gap"
    if value == 2:
        return "2y_gap"
    return "3plus_y_gap"


def _bucket_since_purchase(value: float) -> str:
    if pd.isna(value):
        return "unknown"
    if value >= 90:
        return "no_prior_purchase"
    if value <= 1:
        return "within_1y"
    if value == 2:
        return "2y"
    if value == 3:
        return "3y"
    return "4plus_y"


def _bucket_average_intent(value: float) -> str:
    if pd.isna(value):
        return "no_history"
    if value >= 2.5:
        return "high"
    if value >= 1.75:
        return "medium"
    return "low"


def _bucket_variability(value: float) -> str:
    if pd.isna(value):
        return "no_history"
    if value == 0:
        return "stable"
    if value <= 0.5:
        return "moderate"
    return "volatile"


def _bucket_trend(value: float, n_prior: float) -> str:
    if pd.isna(n_prior) or n_prior < 2 or pd.isna(value):
        return "insufficient_history"
    if value > 0.15:
        return "strengthening"
    if value < -0.15:
        return "weakening"
    return "stable"


def build_profile_cluster(df: pd.DataFrame) -> pd.Series:
    age = df["DEMO02"].fillna(-999).astype("Int64").astype(str)
    income = df["DQ08"].fillna(-999).astype("Int64").astype(str)
    housing = df["DEMO09"].fillna(-999).astype("Int64").astype(str)
    return "age" + age + "_inc" + income + "_home" + housing


def engineer_temporal_features(base: pd.DataFrame) -> pd.DataFrame:
    work = (
        base.sort_values(["IDX", "YEAR"])
        .drop_duplicates(["IDX", "YEAR"], keep="first")
        .copy()
    )

    work["intent_score"] = work["Q1901"].map({1: 3.0, 2: 2.0, 3: 1.0})
    grp = work.groupby("IDX", sort=False)

    prev_year = grp["YEAR"].shift(1)
    work["recency_of_last_response"] = (work["YEAR"] - prev_year).astype("float")
    work["recency_of_last_response"] = work["recency_of_last_response"].fillna(99)

    work["historical_purchase_count_num"] = grp["B"].transform(
        lambda s: s.eq(1).astype(int).cumsum().shift(fill_value=0)
    )
    purchase_year = work["YEAR"].where(work["B"] == 1)
    work["purchase_year_marker"] = purchase_year
    last_purchase_year = grp["purchase_year_marker"].transform(lambda s: s.shift().ffill())
    work["time_since_last_purchase_num"] = (
        work["YEAR"].astype("float") - last_purchase_year.astype("float")
    )
    work["time_since_last_purchase_num"] = work["time_since_last_purchase_num"].fillna(99)

    n_prior = grp.cumcount().astype(float)
    sum_y_prior = grp["intent_score"].cumsum() - work["intent_score"]
    sum_y2_prior = grp["intent_score"].transform(lambda s: (s ** 2).cumsum()) - (
        work["intent_score"] ** 2
    )
    year_float = work["YEAR"].astype(float)
    sum_x_prior = grp["YEAR"].transform(lambda s: s.astype(float).cumsum()) - year_float
    sum_x2_prior = grp["YEAR"].transform(lambda s: (s.astype(float) ** 2).cumsum()) - (
        year_float ** 2
    )
    sum_xy_cum = grp.apply(
        lambda g: (g["YEAR"].astype(float) * g["intent_score"]).cumsum()
    ).reset_index(level=0, drop=True)
    sum_xy_prior = sum_xy_cum - (year_float * work["intent_score"])

    work["average_intention_score_num"] = np.where(
        n_prior > 0,
        sum_y_prior / n_prior,
        np.nan,
    )
    variance = np.where(
        n_prior > 1,
        (sum_y2_prior - (sum_y_prior ** 2) / n_prior) / (n_prior - 1),
        np.nan,
    )
    work["intention_variability_num"] = np.sqrt(np.clip(variance, a_min=0, a_max=None))

    denom = n_prior * sum_x2_prior - (sum_x_prior ** 2)
    slope = np.where(
        (n_prior >= 2) & (np.abs(denom) > 1e-9),
        (n_prior * sum_xy_prior - sum_x_prior * sum_y_prior) / denom,
        np.nan,
    )
    work["trend_in_intention_scores_over_time_num"] = slope

    work["recency_of_last_response_cat"] = work["recency_of_last_response"].map(_bucket_recency)
    work["time_since_last_purchase_cat"] = work["time_since_last_purchase_num"].map(
        _bucket_since_purchase
    )
    work["historical_purchase_count_cat"] = np.select(
        [
            work["historical_purchase_count_num"].eq(0),
            work["historical_purchase_count_num"].eq(1),
        ],
        ["0", "1"],
        default="2plus",
    )
    work["average_intention_score_cat"] = work["average_intention_score_num"].map(
        _bucket_average_intent
    )
    work["intention_variability_cat"] = work["intention_variability_num"].map(
        _bucket_variability
    )
    work["trend_in_intention_scores_over_time_cat"] = [
        _bucket_trend(v, n) for v, n in zip(slope, n_prior)
    ]

    work["profile_cluster"] = build_profile_cluster(work)
    intent_str = work["intent_score"].fillna(-999).astype("Int64").astype(str)
    age_str = work["DEMO02"].fillna(-999).astype("Int64").astype(str)
    income_str = work["DQ08"].fillna(-999).astype("Int64").astype(str)
    work["intention_score_x_income"] = "intent" + intent_str + "_inc" + income_str
    work["intention_score_x_age_group"] = "intent" + intent_str + "_age" + age_str
    work["profile_cluster_x_intention"] = work["profile_cluster"] + "_intent" + intent_str

    nxt = work[["IDX", "YEAR", "B", "Q01010110"]].copy()
    nxt["YEAR"] = nxt["YEAR"] - 1
    nxt = nxt.rename(columns={"B": "B_next1", "Q01010110": "luxury_next1"})

    panel = work.merge(nxt, on=["IDX", "YEAR"], how="inner")
    panel = panel[panel["YEAR"].between(2019, 2024)].copy()
    panel = panel[panel["Q1901"].isin([1, 2, 3])].copy()
    panel = panel[panel["B_next1"].isin([1, 3])].copy()
    panel["y_main"] = (panel["B_next1"] == 1).astype(int)
    panel["y_luxury"] = ((panel["B_next1"] == 1) & (panel["luxury_next1"] == 2)).astype(int)
    panel["luxury_task_eligible"] = panel["luxury_next1"].isin([1, 2])
    return panel.drop(columns=["purchase_year_marker"])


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
        estimator = LGBMClassifier(
            n_estimators=500,
            learning_rate=0.05,
            num_leaves=63,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=RANDOM_SEED,
            class_weight="balanced",
            n_jobs=1,
            verbose=-1,
        )
    else:
        raise ValueError(f"Unsupported sklearn-style model: {model_name}")

    return Pipeline(steps=[("prep", preprocessor), ("model", estimator)])


def evaluate_predictions(y_true: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    pred = np.clip(pred, 1e-6, 1 - 1e-6)
    return {
        "roc_auc": float(roc_auc_score(y_true, pred)),
        "pr_auc": float(average_precision_score(y_true, pred)),
        "brier": float(brier_score_loss(y_true, pred)),
    }


def apply_rare_grouping(
    train: pd.DataFrame,
    valid: pd.DataFrame,
    test: pd.DataFrame,
    features: list[str],
    min_count: int = RARE_THRESHOLD,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    train = train.copy()
    valid = valid.copy()
    test = test.copy()

    for feature in features:
        train[feature] = train[feature].fillna("__MISSING__").astype(str)
        valid[feature] = valid[feature].fillna("__MISSING__").astype(str)
        test[feature] = test[feature].fillna("__MISSING__").astype(str)

        counts = train[feature].value_counts(dropna=False)
        keepers = set(counts[counts >= min_count].index.tolist())

        def collapse(series: pd.Series) -> pd.Series:
            return series.where(series.isin(keepers), "__OTHER__")

        train[feature] = collapse(train[feature])
        valid[feature] = collapse(valid[feature])
        test[feature] = collapse(test[feature])

    return train, valid, test


def prepare_task_data(
    panel: pd.DataFrame,
    target_col: str,
    feature_cols: list[str],
    only_eligible: bool = False,
) -> dict[str, Any]:
    work = panel.copy()
    if only_eligible:
        work = work[work["luxury_task_eligible"] == True].copy()

    train = work[work["YEAR"].between(2019, 2022)].copy()
    valid = work[work["YEAR"] == 2023].copy()
    test = work[work["YEAR"] == 2024].copy()

    features = [c for c in feature_cols if c in work.columns and train[c].notna().any()]
    train, valid, test = apply_rare_grouping(train, valid, test, features)

    return {
        "train": train,
        "valid": valid,
        "test": test,
        "features": features,
        "target_col": target_col,
    }


def run_feature_set_comparison(
    panel: pd.DataFrame,
    feature_sets: dict[str, list[str]],
    out_dir: Path,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for task_name, target_col, only_eligible in [
        ("main_conversion_1y", "y_main", False),
        ("luxury_conversion_1y", "y_luxury", True),
    ]:
        for feature_set_name, feature_cols in feature_sets.items():
            ds = prepare_task_data(panel, target_col, feature_cols, only_eligible=only_eligible)
            train = ds["train"]
            valid = ds["valid"]
            test = ds["test"]
            features = ds["features"]
            cat_features = list(range(len(features)))

            model = CatBoostClassifier(
                loss_function="Logloss",
                eval_metric="AUC",
                iterations=600,
                learning_rate=0.05,
                depth=6,
                random_seed=RANDOM_SEED,
                verbose=False,
                auto_class_weights="Balanced",
            )
            model.fit(train[features], train[target_col], cat_features=cat_features)

            for split_name, frame in [
                ("train", train),
                ("valid_2023", valid),
                ("test_2024", test),
            ]:
                pred = model.predict_proba(frame[features])[:, 1]
                rows.append(
                    {
                        "task": task_name,
                        "feature_set": feature_set_name,
                        "split": split_name,
                        "n": int(len(frame)),
                        "event_rate": float(frame[target_col].mean()),
                        **evaluate_predictions(frame[target_col].to_numpy(), pred),
                    }
                )

    metrics_df = pd.DataFrame(rows)
    metrics_df.to_csv(
        out_dir / "temporal_feature_uplift_metrics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    return metrics_df


def run_model_benchmarks(
    panel: pd.DataFrame,
    feature_cols: list[str],
    out_dir: Path,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    for task_name, target_col, only_eligible in [
        ("main_conversion_1y", "y_main", False),
        ("luxury_conversion_1y", "y_luxury", True),
    ]:
        ds = prepare_task_data(panel, target_col, feature_cols, only_eligible=only_eligible)
        train = ds["train"]
        valid = ds["valid"]
        test = ds["test"]
        features = ds["features"]

        for model_name in ["logistic", "lightgbm"]:
            pipe = build_sklearn_pipeline(model_name)
            pipe.fit(train[features], train[target_col])
            for split_name, frame in [
                ("train", train),
                ("valid_2023", valid),
                ("test_2024", test),
            ]:
                pred = pipe.predict_proba(frame[features])[:, 1]
                rows.append(
                    {
                        "task": task_name,
                        "model": model_name,
                        "split": split_name,
                        "n": int(len(frame)),
                        "event_rate": float(frame[target_col].mean()),
                        **evaluate_predictions(frame[target_col].to_numpy(), pred),
                    }
                )

        cat_features = list(range(len(features)))
        model = CatBoostClassifier(
            loss_function="Logloss",
            eval_metric="AUC",
            iterations=600,
            learning_rate=0.05,
            depth=6,
            random_seed=RANDOM_SEED,
            verbose=False,
            auto_class_weights="Balanced",
        )
        model.fit(train[features], train[target_col], cat_features=cat_features)
        for split_name, frame in [("train", train), ("valid_2023", valid), ("test_2024", test)]:
            pred = model.predict_proba(frame[features])[:, 1]
            rows.append(
                {
                    "task": task_name,
                    "model": "catboost",
                    "split": split_name,
                    "n": int(len(frame)),
                    "event_rate": float(frame[target_col].mean()),
                    **evaluate_predictions(frame[target_col].to_numpy(), pred),
                }
            )

    bench_df = pd.DataFrame(rows)
    bench_df.to_csv(
        out_dir / "temporal_model_benchmark_metrics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    return bench_df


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


def sample_tuning_train(train: pd.DataFrame, target_col: str, sample_size: int = 25000) -> pd.DataFrame:
    if len(train) <= sample_size:
        return train.copy()

    pos = train[train[target_col] == 1]
    neg = train[train[target_col] == 0]
    pos_n = int(sample_size * (len(pos) / len(train)))
    pos_n = max(1000, min(len(pos), pos_n))
    neg_n = min(len(neg), sample_size - pos_n)

    sampled = pd.concat(
        [
            pos.sample(n=pos_n, random_state=RANDOM_SEED),
            neg.sample(n=neg_n, random_state=RANDOM_SEED),
        ],
        axis=0,
    ).sample(frac=1.0, random_state=RANDOM_SEED)
    return sampled


def tune_and_score_catboost(
    panel: pd.DataFrame,
    feature_cols: list[str],
    out_dir: Path,
    n_trials: int = 8,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(RANDOM_SEED)
    metrics_rows: list[dict[str, Any]] = []
    reliability_rows: list[dict[str, Any]] = []
    targeting_rows: list[dict[str, Any]] = []
    importance_rows: list[dict[str, Any]] = []

    for task_name, target_col, only_eligible in [
        ("main_conversion_1y", "y_main", False),
        ("luxury_conversion_1y", "y_luxury", True),
    ]:
        ds = prepare_task_data(panel, target_col, feature_cols, only_eligible=only_eligible)
        train = ds["train"]
        valid = ds["valid"]
        test = ds["test"]
        features = ds["features"]
        cat_features = list(range(len(features)))

        tune_train = sample_tuning_train(train, target_col=target_col)
        best_score = -1.0
        best_trial: dict[str, Any] | None = None
        trial_rows: list[dict[str, Any]] = []

        for trial in range(1, n_trials + 1):
            params = random_params(rng)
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
                **params,
            )
            model.fit(
                tune_train[features],
                tune_train[target_col],
                eval_set=(valid[features], valid[target_col]),
                cat_features=cat_features,
                use_best_model=True,
            )
            pred_valid = model.predict_proba(valid[features])[:, 1]
            metric = evaluate_predictions(valid[target_col].to_numpy(), pred_valid)
            row = {"task": task_name, "trial": trial, **params, **metric, "score": metric["pr_auc"]}
            trial_rows.append(row)
            if metric["pr_auc"] > best_score:
                best_score = metric["pr_auc"]
                best_trial = row

        if best_trial is None:
            raise RuntimeError(f"No best trial found for {task_name}.")

        trials_df = pd.DataFrame(trial_rows).sort_values("score", ascending=False).reset_index(drop=True)
        trials_df.to_csv(
            out_dir / f"temporal_catboost_tuning_trials_{task_name}.csv",
            index=False,
            encoding="utf-8-sig",
        )

        final_params = {
            "depth": int(best_trial["depth"]),
            "learning_rate": float(best_trial["learning_rate"]),
            "l2_leaf_reg": float(best_trial["l2_leaf_reg"]),
            "bagging_temperature": float(best_trial["bagging_temperature"]),
            "random_strength": float(best_trial["random_strength"]),
            "rsm": float(best_trial["rsm"]),
            "min_data_in_leaf": int(best_trial["min_data_in_leaf"]),
            "border_count": int(best_trial["border_count"]),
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
            **final_params,
        )
        model.fit(
            train[features],
            train[target_col],
            eval_set=(valid[features], valid[target_col]),
            cat_features=cat_features,
            use_best_model=True,
        )

        pred_valid = model.predict_proba(valid[features])[:, 1]
        pred_test = model.predict_proba(test[features])[:, 1]
        raw_valid = model.predict(valid[features], prediction_type="RawFormulaVal")
        raw_test = model.predict(test[features], prediction_type="RawFormulaVal")

        calibrator = LogisticRegression(solver="lbfgs", max_iter=1000)
        calibrator.fit(np.asarray(raw_valid).reshape(-1, 1), valid[target_col].to_numpy())
        pred_valid_platt = calibrator.predict_proba(np.asarray(raw_valid).reshape(-1, 1))[:, 1]
        pred_test_platt = calibrator.predict_proba(np.asarray(raw_test).reshape(-1, 1))[:, 1]

        for method, split_name, y_true, pred in [
            ("uncalibrated", "valid_2023", valid[target_col].to_numpy(), pred_valid),
            ("uncalibrated", "test_2024", test[target_col].to_numpy(), pred_test),
            ("platt", "valid_2023", valid[target_col].to_numpy(), pred_valid_platt),
            ("platt", "test_2024", test[target_col].to_numpy(), pred_test_platt),
        ]:
            metrics_rows.append(
                {
                    "task": task_name,
                    "method": method,
                    "split": split_name,
                    "n": int(len(y_true)),
                    "event_rate": float(np.mean(y_true)),
                    **evaluate_predictions(y_true, pred),
                }
            )

        rel_bins = pd.qcut(pred_test_platt, q=10, labels=False, duplicates="drop")
        rel_df = (
            pd.DataFrame({"y": test[target_col].to_numpy(), "pred": pred_test_platt, "bin": rel_bins})
            .groupby("bin", as_index=False)
            .agg(n=("y", "size"), mean_pred=("pred", "mean"), event_rate=("y", "mean"))
        )
        rel_df["task"] = task_name
        reliability_rows.extend(rel_df.to_dict(orient="records"))

        scored_test = test[["IDX", "YEAR", target_col]].copy()
        scored_test = scored_test.rename(columns={target_col: "y_true"})
        scored_test["score"] = pred_test_platt
        scored_test = scored_test.sort_values("score", ascending=False).reset_index(drop=True)
        n_total = len(scored_test)
        base_rate = float(scored_test["y_true"].mean())
        total_pos = int(scored_test["y_true"].sum())
        for coverage in [0.1, 0.2, 0.3]:
            k = max(1, int(np.ceil(n_total * coverage)))
            top = scored_test.iloc[:k].copy()
            precision = float(top["y_true"].mean())
            captured = int(top["y_true"].sum())
            targeting_rows.append(
                {
                    "task": task_name,
                    "coverage_pct": int(coverage * 100),
                    "n_targeted": int(k),
                    "base_event_rate": base_rate,
                    "precision_in_target": precision,
                    "lift_vs_base": float(precision / base_rate) if base_rate > 0 else np.nan,
                    "capture_rate": float(captured / total_pos) if total_pos > 0 else np.nan,
                    "score_threshold": float(top["score"].iloc[-1]),
                }
            )

        importance = model.get_feature_importance()
        for feature, score in sorted(zip(features, importance), key=lambda x: x[1], reverse=True):
            importance_rows.append(
                {
                    "task": task_name,
                    "feature": feature,
                    "importance": float(score),
                }
            )

        (out_dir / f"temporal_catboost_best_params_{task_name}.json").write_text(
            json.dumps(best_trial, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    metrics_df = pd.DataFrame(metrics_rows)
    reliability_df = pd.DataFrame(reliability_rows)
    targeting_df = pd.DataFrame(targeting_rows)
    importance_df = pd.DataFrame(importance_rows)

    metrics_df.to_csv(
        out_dir / "temporal_catboost_calibrated_metrics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    reliability_df.to_csv(
        out_dir / "temporal_catboost_calibration_reliability.csv",
        index=False,
        encoding="utf-8-sig",
    )
    targeting_df.to_csv(
        out_dir / "temporal_operating_targeting_table_test2024.csv",
        index=False,
        encoding="utf-8-sig",
    )
    importance_df.to_csv(
        out_dir / "temporal_feature_importance.csv",
        index=False,
        encoding="utf-8-sig",
    )
    return metrics_df, reliability_df, targeting_df, importance_df


def summarize_results(
    feature_metrics: pd.DataFrame,
    benchmark_metrics: pd.DataFrame,
    calibrated_metrics: pd.DataFrame,
    targeting_df: pd.DataFrame,
    importance_df: pd.DataFrame,
    out_dir: Path,
) -> dict[str, Any]:
    summary: dict[str, Any] = {"generated_at": datetime.now().isoformat(timespec="seconds")}

    uplift_summary: dict[str, Any] = {}
    for task_name in feature_metrics["task"].unique():
        test_df = feature_metrics[
            (feature_metrics["task"] == task_name) & (feature_metrics["split"] == "test_2024")
        ].set_index("feature_set")
        baseline_pr = float(test_df.loc["intent_only", "pr_auc"])
        baseline_prev = float(test_df.loc["intent_only", "event_rate"])
        uplift_summary[task_name] = {
            fs: {
                "roc_auc": float(test_df.loc[fs, "roc_auc"]),
                "pr_auc": float(test_df.loc[fs, "pr_auc"]),
                "pr_auc_minus_prevalence": float(test_df.loc[fs, "pr_auc"] - test_df.loc[fs, "event_rate"]),
                "pr_auc_lift_vs_prevalence": float(test_df.loc[fs, "pr_auc"] / test_df.loc[fs, "event_rate"]),
                "delta_pr_auc_vs_intent_only": float(test_df.loc[fs, "pr_auc"] - baseline_pr),
                "baseline_prevalence": baseline_prev,
            }
            for fs in test_df.index
        }
    summary["feature_uplift_test_2024"] = uplift_summary

    benchmark_summary: dict[str, Any] = {}
    bench_test = benchmark_metrics[benchmark_metrics["split"] == "test_2024"].copy()
    for task_name in bench_test["task"].unique():
        task_df = bench_test[bench_test["task"] == task_name].set_index("model")
        benchmark_summary[task_name] = {
            model: {
                "roc_auc": float(task_df.loc[model, "roc_auc"]),
                "pr_auc": float(task_df.loc[model, "pr_auc"]),
                "brier": float(task_df.loc[model, "brier"]),
            }
            for model in task_df.index
        }
    summary["benchmark_test_2024"] = benchmark_summary

    calibrated_summary: dict[str, Any] = {}
    cal_test = calibrated_metrics[calibrated_metrics["split"] == "test_2024"].copy()
    for task_name in cal_test["task"].unique():
        task_df = cal_test[cal_test["task"] == task_name].set_index("method")
        calibrated_summary[task_name] = {
            method: {
                "roc_auc": float(task_df.loc[method, "roc_auc"]),
                "pr_auc": float(task_df.loc[method, "pr_auc"]),
                "brier": float(task_df.loc[method, "brier"]),
            }
            for method in task_df.index
        }
    summary["calibrated_test_2024"] = calibrated_summary

    summary["targeting_test_2024"] = {}
    for task_name in targeting_df["task"].unique():
        task_df = targeting_df[targeting_df["task"] == task_name].set_index("coverage_pct")
        summary["targeting_test_2024"][task_name] = {
            str(cov): {
                "precision_in_target": float(task_df.loc[cov, "precision_in_target"]),
                "lift_vs_base": float(task_df.loc[cov, "lift_vs_base"]),
                "capture_rate": float(task_df.loc[cov, "capture_rate"]),
            }
            for cov in task_df.index
        }

    summary["top_engineered_features"] = {}
    engineered_markers = {
        "recency_of_last_response_cat",
        "time_since_last_purchase_cat",
        "historical_purchase_count_cat",
        "average_intention_score_cat",
        "intention_variability_cat",
        "trend_in_intention_scores_over_time_cat",
        "intention_score_x_income",
        "intention_score_x_age_group",
        "profile_cluster",
        "profile_cluster_x_intention",
    }
    for task_name in importance_df["task"].unique():
        task_df = importance_df[importance_df["task"] == task_name].copy()
        eng_df = task_df[task_df["feature"].isin(engineered_markers)].sort_values(
            "importance", ascending=False
        )
        summary["top_engineered_features"][task_name] = eng_df.head(5).to_dict(orient="records")

    summary_path = out_dir / "temporal_analysis_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    base_dir = Path.cwd()
    csv_path = base_dir / "auto.csv"
    if not csv_path.exists():
        raise FileNotFoundError("auto.csv not found.")

    out_dir = base_dir / "parsed_output" / "modeling_assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    raw = load_base_panel(csv_path)
    panel = engineer_temporal_features(raw)

    base_features = [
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
    engineered_features = [
        "recency_of_last_response_cat",
        "time_since_last_purchase_cat",
        "trend_in_intention_scores_over_time_cat",
        "historical_purchase_count_cat",
        "average_intention_score_cat",
        "intention_variability_cat",
        "intention_score_x_income",
        "intention_score_x_age_group",
        "profile_cluster",
        "profile_cluster_x_intention",
    ]

    feature_sets = {
        "intent_only": ["Q1901"],
        "survey_profile": base_features,
        "survey_profile_plus_temporal": base_features + engineered_features,
    }

    feature_metrics = run_feature_set_comparison(panel, feature_sets, out_dir)
    benchmark_metrics = run_model_benchmarks(panel, feature_sets["survey_profile_plus_temporal"], out_dir)
    calibrated_metrics, reliability_df, targeting_df, importance_df = tune_and_score_catboost(
        panel,
        feature_sets["survey_profile_plus_temporal"],
        out_dir,
        n_trials=8,
    )

    summary = summarize_results(
        feature_metrics,
        benchmark_metrics,
        calibrated_metrics,
        targeting_df,
        importance_df,
        out_dir,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
