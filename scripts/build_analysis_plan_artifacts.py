from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def existing_columns(csv_path: Path) -> list[str]:
    return pd.read_csv(csv_path, encoding="utf-8-sig", nrows=0).columns.tolist()


def pick_existing(candidates: list[str], cols: list[str]) -> list[str]:
    colset = set(cols)
    return [c for c in candidates if c in colset]


def build_panel_tables(auto_csv_path: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    usecols = [
        "IDX",
        "YEAR",
        "Q1901",
        "Q190208",
        "Q190210",
        "Q191108",
        "Q191110",
        "A",
        "B",
        "C",
        "E",
        "Q01010108",
        "Q01010110",
        "DEMO01",
        "DEMO02",
        "DEMO08",
        "DQ08",
        "WT",
        "WT2",
    ]

    cols = existing_columns(auto_csv_path)
    usecols = [c for c in usecols if c in cols]
    df = pd.read_csv(auto_csv_path, encoding="utf-8-sig", usecols=usecols, low_memory=False)

    for c in usecols:
        if c == "IDX":
            continue
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["YEAR"] = df["YEAR"].astype("Int64")

    duplicate_idx_year = int(df.duplicated(subset=["IDX", "YEAR"]).sum())
    base = df.sort_values(["IDX", "YEAR"]).drop_duplicates(["IDX", "YEAR"], keep="first").copy()

    idx_years = base.dropna(subset=["IDX", "YEAR"]).groupby("IDX")["YEAR"].nunique()
    panel_summary = {
        "rows_raw": int(len(df)),
        "rows_idx_year_unique": int(len(base)),
        "duplicate_idx_year_rows": duplicate_idx_year,
        "years": sorted([int(y) for y in base["YEAR"].dropna().unique().tolist()]),
        "unique_idx": int(idx_years.shape[0]),
        "idx_with_2plus_years": int((idx_years >= 2).sum()),
        "idx_with_3plus_years": int((idx_years >= 3).sum()),
        "idx_with_4plus_years": int((idx_years >= 4).sum()),
        "idx_year_count_distribution": {
            str(int(k)): int(v)
            for k, v in idx_years.value_counts().sort_index().items()
        },
    }

    cur = base.copy()
    horizon_map = {1: "B", 2: "E", 3: "C"}
    for h, out_col in horizon_map.items():
        nxt = base[["IDX", "YEAR", out_col, "Q01010108", "Q01010110"]].copy()
        nxt["YEAR"] = nxt["YEAR"] - h
        nxt = nxt.rename(
            columns={
                out_col: f"Y{h}_purchase",
                "Q01010108": f"Y{h}_actual_import",
                "Q01010110": f"Y{h}_actual_luxury",
            }
        )
        cur = cur.merge(nxt, on=["IDX", "YEAR"], how="left")

    cur = cur[cur["Q1901"].isin([1, 2, 3])].copy()
    cur["intend_new"] = cur["Q1901"].isin([1, 2]).astype(int)
    cur["intend_import"] = cur[["Q190208", "Q191108"]].eq(2).any(axis=1).astype(int)
    cur["intend_luxury"] = cur[["Q190210", "Q191110"]].eq(2).any(axis=1).astype(int)

    overall_rows: list[dict[str, Any]] = []
    yearly_rows: list[dict[str, Any]] = []
    segment_rows: list[dict[str, Any]] = []

    for h in [1, 2, 3]:
        y = f"Y{h}_purchase"
        t = cur[cur[y].isin([1, 3])].copy()
        t["target_purchase"] = (t[y] == 1).astype(int)

        # Overall by intention
        overall = t.groupby("intend_new")["target_purchase"].agg(["mean", "count"]).reset_index()
        for _, r in overall.iterrows():
            overall_rows.append(
                {
                    "horizon_years": h,
                    "group": "intend_new",
                    "group_value": int(r["intend_new"]),
                    "conversion_rate": float(r["mean"]),
                    "n": int(r["count"]),
                }
            )

        # Yearly among intend_new=1
        yearly = (
            t[t["intend_new"] == 1]
            .groupby("YEAR")["target_purchase"]
            .agg(["mean", "count"])
            .reset_index()
        )
        for _, r in yearly.iterrows():
            yearly_rows.append(
                {
                    "horizon_years": h,
                    "base_year": int(r["YEAR"]),
                    "conversion_rate": float(r["mean"]),
                    "n": int(r["count"]),
                }
            )

        # Segments among intend_new=1
        segment_specs = [
            ("intend_luxury", "intent_luxury"),
            ("intend_import", "intent_import"),
            ("DEMO01", "sex"),
            ("DEMO02", "age_10yr_band"),
            ("DEMO08", "income_household"),
            ("DQ08", "income_detail"),
        ]
        for col, name in segment_specs:
            if col not in t.columns:
                continue
            seg = t[(t["intend_new"] == 1) & t[col].notna()].groupby(col)["target_purchase"].agg(["mean", "count"]).reset_index()
            for _, r in seg.iterrows():
                segment_rows.append(
                    {
                        "horizon_years": h,
                        "segment": name,
                        "segment_value": str(r[col]),
                        "conversion_rate": float(r["mean"]),
                        "n": int(r["count"]),
                    }
                )

        # Luxury purchase conversion among intend_new=1
        lux_col = f"Y{h}_actual_luxury"
        if lux_col in t.columns:
            seg = (
                t[(t["intend_new"] == 1) & t[lux_col].isin([1, 2])]
                .groupby(lux_col)["target_purchase"]
                .agg(["mean", "count"])
                .reset_index()
            )
            for _, r in seg.iterrows():
                segment_rows.append(
                    {
                        "horizon_years": h,
                        "segment": "actual_next_luxury_public_flag",
                        "segment_value": str(int(r[lux_col])),
                        "conversion_rate": float(r["mean"]),
                        "n": int(r["count"]),
                    }
                )

        # Luxury target rate itself: P(purchase and luxury) among intend_new=1
        if f"Y{h}_actual_luxury" in t.columns:
            u = t[(t["intend_new"] == 1) & t[f"Y{h}_actual_luxury"].isin([1, 2])].copy()
            if len(u) > 0:
                u["target_luxury_purchase"] = (
                    (u["target_purchase"] == 1) & (u[f"Y{h}_actual_luxury"] == 2)
                ).astype(int)
                overall_rows.append(
                    {
                        "horizon_years": h,
                        "group": "intend_new=1_luxury_purchase_target_rate",
                        "group_value": 1,
                        "conversion_rate": float(u["target_luxury_purchase"].mean()),
                        "n": int(len(u)),
                    }
                )

    overall_df = pd.DataFrame(overall_rows)
    yearly_df = pd.DataFrame(yearly_rows)
    segment_df = pd.DataFrame(segment_rows)
    return overall_df, yearly_df, segment_df, panel_summary


def build_variable_groups(auto_csv_path: Path) -> dict[str, Any]:
    cols = existing_columns(auto_csv_path)

    id_vars = pick_existing(["IDX", "YEAR", "WT", "WT2", "PANEL_Yes"], cols)
    intent_core = pick_existing(
        [
            "Q1901",
            "Q190201",
            "Q190202",
            "Q190204",
            "Q190208",
            "Q190210",
            "Q191101",
            "Q191102",
            "Q191104",
            "Q191108",
            "Q191110",
        ],
        cols,
    )
    actual_behavior = pick_existing(
        [
            "A",
            "B",
            "E",
            "C",
            "Q01010101",
            "Q01010102",
            "Q01010108",
            "Q01010110",
        ],
        cols,
    )
    respondent_profile = pick_existing(
        [
            "DEMO01",
            "DEMO02",
            "DEMO03",
            "DEMO04",
            "DEMO05",
            "DEMO06",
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
        ],
        cols,
    )
    psychographic = pick_existing(["DQ6_1", "DQ6_2", "DQ6_3", "DQ6_4", "DQ7_1", "DQ7_2", "DQ7_3", "DQ7_4"], cols)

    return {
        "id_and_weights": id_vars,
        "intent_core": intent_core,
        "actual_behavior": actual_behavior,
        "respondent_profile": respondent_profile,
        "psychographic": psychographic,
        "targets": {
            "main_conversion_model": {
                "target_1y": "B at YEAR+1 equals 1",
                "target_2y": "E at YEAR+2 equals 1",
                "target_3y": "C at YEAR+3 equals 1",
                "base_population": "Q1901 in {1,2,3}",
            },
            "luxury_conversion_model": {
                "target_luxury_1y": "B at YEAR+1 equals 1 and Q01010110 at YEAR+1 equals 2 (Luxury)",
                "base_population": "Q1901 in {1,2} and valid next-year luxury/public label",
            },
        },
    }


def write_analysis_plan_markdown(
    output_md: Path,
    panel_summary: dict[str, Any],
    overall_df: pd.DataFrame,
) -> None:
    one_year = overall_df[
        (overall_df["horizon_years"] == 1) & (overall_df["group"] == "intend_new")
    ].copy()
    rate_intend1 = None
    rate_intend0 = None
    n1 = None
    n0 = None
    if not one_year.empty:
        r1 = one_year[one_year["group_value"] == 1]
        r0 = one_year[one_year["group_value"] == 0]
        if not r1.empty:
            rate_intend1 = float(r1.iloc[0]["conversion_rate"])
            n1 = int(r1.iloc[0]["n"])
        if not r0.empty:
            rate_intend0 = float(r0.iloc[0]["conversion_rate"])
            n0 = int(r0.iloc[0]["n"])

    lines = []
    lines.append("# 자동차 구매전환 예측 분석계획 (2019-2025)")
    lines.append("")
    lines.append("## 1) 목표")
    lines.append("- 목표 A: 구매의향 응답으로부터 실제 구매전환(1/2/3년)을 예측")
    lines.append("- 목표 B: 고급차(Luxury) 구매전환 별도 예측모델 구축")
    lines.append("")
    lines.append("## 2) 데이터 상태")
    lines.append(f"- 분석 기간: 2019~2025 (YEAR)")
    lines.append(f"- IDX 고유 응답자: {panel_summary['unique_idx']:,}")
    lines.append(f"- 2개년 이상 추적 가능한 패널: {panel_summary['idx_with_2plus_years']:,}")
    lines.append(f"- IDX-YEAR 중복: {panel_summary['duplicate_idx_year_rows']:,} (0이면 패널정합 양호)")
    if rate_intend1 is not None and rate_intend0 is not None:
        lines.append(
            f"- 1년 전환 기초치: 의향군(Q1901=1/2) {rate_intend1:.3%} (n={n1:,}), 비의향군(Q1901=3) {rate_intend0:.3%} (n={n0:,})"
        )
    lines.append("")
    lines.append("## 3) 타깃 정의")
    lines.append("- 메인 1년 전환: `B(Y+1)=1`")
    lines.append("- 메인 2년 전환: `E(Y+2)=1`")
    lines.append("- 메인 3년 전환: `C(Y+3)=1`")
    lines.append("- 고급차 1년 전환: `B(Y+1)=1` AND `Q01010110(Y+1)=2`")
    lines.append("")
    lines.append("## 4) 모델링 전략")
    lines.append("- Stage 1(기준선): 로지스틱 회귀 + 단순 규칙기반 전환표")
    lines.append("- Stage 2(주력): 트리기반 부스팅(CatBoost/LightGBM/XGBoost) + 시계열 OOT 검증")
    lines.append("- Stage 3(운영): 연도별 보정(calibration) 및 세그먼트별 컷오프 적용")
    lines.append("")
    lines.append("## 5) 검증 설계")
    lines.append("- 권장 OOT 분할:")
    lines.append("  - 1년 모델: 학습 2019-2022, 검증 2023, 테스트 2024")
    lines.append("  - 2년 모델: 학습 2019-2021, 검증 2022, 테스트 2023")
    lines.append("  - 3년 모델: 학습 2019-2020, 검증 2021, 테스트 2022")
    lines.append("- 지표: ROC-AUC, PR-AUC, Brier score, decile lift, calibration")
    lines.append("")
    lines.append("## 6) 산출물")
    lines.append("- 전환률 테이블(`conversion_overall.csv`, `conversion_by_year.csv`, `conversion_by_segment.csv`)")
    lines.append("- 변수그룹 정의(`model_variable_groups.json`)")
    lines.append("- 데이터 보관 매니페스트(`storage_manifest.json`, sha256)")
    lines.append("")
    lines.append("## 7) 주의사항")
    lines.append("- 2025년 `A`는 6개월 정의이므로 연도간 비교 시 `B/E/C`를 우선 사용")
    lines.append("- 연도별 문항 변경 가능성 때문에 모델 학습 전 공통 변수 교집합/가용률 점검 필요")
    lines.append("- 동일 IDX 반복응답을 사용하므로 누수 방지를 위해 IDX 기준 분할 규칙 병행 권장")

    output_md.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    base_dir = Path.cwd()
    parsed_dir = base_dir / "parsed_output"
    model_dir = parsed_dir / "modeling_assets"
    model_dir.mkdir(parents=True, exist_ok=True)

    auto_csv = base_dir / "auto.csv"
    if not auto_csv.exists():
        raise FileNotFoundError("auto.csv is required.")

    overall_df, yearly_df, segment_df, panel_summary = build_panel_tables(auto_csv)
    variable_groups = build_variable_groups(auto_csv)

    overall_path = model_dir / "conversion_overall.csv"
    yearly_path = model_dir / "conversion_by_year.csv"
    segment_path = model_dir / "conversion_by_segment.csv"
    panel_path = model_dir / "panel_structure_summary.json"
    vars_path = model_dir / "model_variable_groups.json"
    plan_md = model_dir / "analysis_plan.md"

    overall_df.to_csv(overall_path, index=False, encoding="utf-8-sig")
    yearly_df.to_csv(yearly_path, index=False, encoding="utf-8-sig")
    segment_df.to_csv(segment_path, index=False, encoding="utf-8-sig")
    panel_path.write_text(json.dumps(panel_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    vars_path.write_text(json.dumps(variable_groups, ensure_ascii=False, indent=2), encoding="utf-8")
    write_analysis_plan_markdown(plan_md, panel_summary, overall_df)

    # Storage manifest for key assets
    tracked = [
        base_dir / "auto.csv",
        parsed_dir / "auto.parquet",
        parsed_dir / "standard_data_dictionary.csv",
        parsed_dir / "standard_data_dictionary.json",
        parsed_dir / "data_dictionary.json",
        parsed_dir / "variable_info_2025_normalized.csv",
        parsed_dir / "variable_value_labels_long.csv",
        overall_path,
        yearly_path,
        segment_path,
        panel_path,
        vars_path,
        plan_md,
        model_dir / "external_model_reference.md",
        model_dir / "feature_uplift_oot_metrics.csv",
        model_dir / "feature_uplift_oot_summary.json",
        model_dir / "model_benchmark_oot_metrics.csv",
        model_dir / "model_benchmark_oot_summary.json",
        model_dir / "catboost_tuning_trials_main_conversion_1y.csv",
        model_dir / "catboost_tuning_trials_luxury_conversion_1y.csv",
        model_dir / "catboost_best_params_main_conversion_1y.json",
        model_dir / "catboost_best_params_luxury_conversion_1y.json",
        model_dir / "model_benchmark_oot_tuned_metrics.csv",
        model_dir / "model_benchmark_oot_tuned_comparison.csv",
        model_dir / "model_benchmark_oot_tuned_summary.json",
        model_dir / "model_benchmark_oot_calibrated_metrics.csv",
        model_dir / "model_benchmark_oot_calibrated_comparison.csv",
        model_dir / "model_benchmark_oot_calibration_reliability.csv",
        model_dir / "model_benchmark_oot_calibrated_summary.json",
        model_dir / "operating_targeting_table_test2024.csv",
        model_dir / "operating_targeting_table_summary.json",
        model_dir / "scored_test2024_main_conversion.csv",
        model_dir / "scored_test2024_luxury_conversion.csv",
        model_dir / "minimal_feature_tradeoff.csv",
        model_dir / "minimal_feature_recommendation.json",
        parsed_dir / "paper_draft" / "manuscript_draft_apa.md",
        parsed_dir / "paper_draft" / "paper_fig1_pipeline.html",
        parsed_dir / "paper_draft" / "paper_fig2_oot_timeline.html",
        parsed_dir / "paper_draft" / "paper_fig3_performance_targeting.html",
        parsed_dir / "paper_draft" / "README.md",
    ]
    manifest_items: list[dict[str, Any]] = []
    for path in tracked:
        if not path.exists():
            continue
        manifest_items.append(
            {
                "path": str(path.resolve()),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "modified_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
            }
        )
    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "item_count": len(manifest_items),
        "items": manifest_items,
    }
    manifest_path = model_dir / "storage_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "output_dir": str(model_dir.resolve()),
        "files": [
            overall_path.name,
            yearly_path.name,
            segment_path.name,
            panel_path.name,
            vars_path.name,
            plan_md.name,
            manifest_path.name,
        ],
        "panel_summary": panel_summary,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
