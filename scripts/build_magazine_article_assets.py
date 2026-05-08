from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd


ROOT = Path.cwd()
OUT_DIR = ROOT / "parsed_output" / "article_assets"
MODELING_DIR = ROOT / "parsed_output" / "modeling_assets"


def configure_fonts() -> None:
    preferred = ["Malgun Gothic", "AppleGothic", "NanumGothic"]
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in preferred:
        if name in available:
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False


def normalize_weight(series: pd.Series) -> pd.Series:
    weight = pd.to_numeric(series, errors="coerce").fillna(1.0)
    return weight.where(weight > 0, 1.0).astype(float)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_label_map(variable_name: str) -> dict[int, str]:
    labels = pd.read_csv(
        ROOT / "parsed_output" / "variable_value_labels_long.csv",
        encoding="utf-8-sig",
        low_memory=False,
    )
    labels["variable_name"] = labels["variable_name"].astype(str)
    labels["code"] = pd.to_numeric(labels["code"], errors="coerce")
    sub = labels[labels["variable_name"] == variable_name].dropna(subset=["code"])
    sub = sub.drop_duplicates(subset=["code"], keep="last")
    return {int(row["code"]): str(row["label"]) for _, row in sub.iterrows()}


def load_region_premium_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    brand = pd.read_csv(
        MODELING_DIR / "predicted_2026_brand_from_2025.csv",
        encoding="utf-8-sig",
        low_memory=False,
    )
    purchase = pd.read_csv(
        MODELING_DIR / "predicted_2026_main_purchase_from_2025.csv",
        encoding="utf-8-sig",
        usecols=["IDX", "YEAR", "DEMO09"],
        low_memory=False,
    )
    auto_headers = pd.read_csv(ROOT / "auto.csv", encoding="utf-8-sig", nrows=0).columns.tolist()
    raw_cols = [c for c in ["IDX", "YEAR", "SQ06", "SQ0601"] if c in auto_headers]
    raw = pd.read_csv(ROOT / "auto.csv", encoding="utf-8-sig", usecols=raw_cols, low_memory=False)

    for frame in [brand, purchase, raw]:
        frame["YEAR"] = pd.to_numeric(frame["YEAR"], errors="coerce").astype("Int64")
    for col in ["WT", "pred_main_purchase_2026", "pred_brand_condprob_16", "pred_brand_condprob_22", "pred_brand_condprob_33", "Q190202"]:
        if col in brand.columns:
            brand[col] = pd.to_numeric(brand[col], errors="coerce").fillna(0.0)
    for col in ["DEMO09", "SQ06", "SQ0601"]:
        if col in purchase.columns:
            purchase[col] = pd.to_numeric(purchase[col], errors="coerce")
        if col in raw.columns:
            raw[col] = pd.to_numeric(raw[col], errors="coerce")

    merged = brand.merge(purchase, on=["IDX", "YEAR"], how="left", validate="one_to_one")
    merged = merged.merge(raw, on=["IDX", "YEAR"], how="left", validate="one_to_one")
    merged["WT"] = normalize_weight(merged["WT"])
    merged["premium_trio_prob_if_purchase"] = (
        merged["pred_brand_condprob_16"]
        + merged["pred_brand_condprob_22"]
        + merged["pred_brand_condprob_33"]
    )
    merged["premium_trio_score"] = (
        merged["pred_main_purchase_2026"] * merged["premium_trio_prob_if_purchase"]
    )

    region_labels = load_label_map("DEMO09")
    class_labels = load_label_map("Q190202")

    region_rows = []
    for key, group in merged[merged["DEMO09"].notna()].groupby("DEMO09", dropna=True):
        region_rows.append(
            {
                "region_code": int(key),
                "region_label": region_labels.get(int(key), str(int(key))),
                "weight_sum": float(group["WT"].sum()),
                "weighted_mean_premium_score": float(
                    np.average(group["premium_trio_score"], weights=group["WT"])
                ),
                "weighted_expected_premium_buyers_2026": float(
                    (group["premium_trio_score"] * group["WT"]).sum()
                ),
            }
        )
    region_df = pd.DataFrame(region_rows).sort_values(
        "weighted_expected_premium_buyers_2026",
        ascending=False,
    )

    class_rows = []
    for key, group in merged[merged["Q190202"].notna()].groupby("Q190202", dropna=True):
        class_rows.append(
            {
                "class_code": int(key),
                "class_label": class_labels.get(int(key), str(int(key))),
                "weight_sum": float(group["WT"].sum()),
                "weighted_mean_premium_score": float(
                    np.average(group["premium_trio_score"], weights=group["WT"])
                ),
                "weighted_expected_premium_buyers_2026": float(
                    (group["premium_trio_score"] * group["WT"]).sum()
                ),
            }
        )
    class_df = pd.DataFrame(class_rows).sort_values(
        "weighted_expected_premium_buyers_2026",
        ascending=False,
    )
    return region_df, class_df


def write_markdown_table(df: pd.DataFrame, path: Path) -> None:
    path.write_text(df.to_markdown(index=False), encoding="utf-8")


def plot_overall_vs_premium(summary: dict, brand_summary: pd.DataFrame, out_path: Path) -> None:
    expected_total = summary["prediction_summary_2025"]["weighted_expected_purchasers_2026"]
    premium_total = float(
        brand_summary[brand_summary["brand_code"].isin(["16", "22", "33"])]["weighted_expected_buyers_2026"].sum()
    )
    fig, ax = plt.subplots(figsize=(8, 5))
    labels = ["All expected buyers", "Premium trio expected buyers"]
    values = [expected_total, premium_total]
    colors = ["#1f4e79", "#b85c38"]
    bars = ax.bar(labels, values, color=colors, width=0.55)
    ax.set_ylabel("Weighted expected buyers")
    ax.set_title("2026 expected buyers: total market vs premium trio")
    ax.spines[["top", "right"]].set_visible(False)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + max(values) * 0.02, f"{value:,.0f}", ha="center", va="bottom", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_luxury_targeting(operating_df: pd.DataFrame, out_path: Path) -> None:
    luxury = operating_df[operating_df["task"] == "luxury_conversion_1y"].copy()
    fig, ax1 = plt.subplots(figsize=(8, 5))
    x = luxury["coverage_pct"].astype(int)
    ax1.plot(x, luxury["capture_rate"] * 100, color="#1f4e79", marker="o", linewidth=2.5, label="Captured luxury buyers")
    ax1.set_xlabel("Top scored population share (%)")
    ax1.set_ylabel("Captured luxury buyers (%)", color="#1f4e79")
    ax1.tick_params(axis="y", labelcolor="#1f4e79")
    ax1.set_ylim(0, 100)

    ax2 = ax1.twinx()
    ax2.plot(x, luxury["lift_vs_base"], color="#b85c38", marker="s", linewidth=2.5, label="Lift vs base")
    ax2.set_ylabel("Lift vs base", color="#b85c38")
    ax2.tick_params(axis="y", labelcolor="#b85c38")
    ax2.set_ylim(0, max(luxury["lift_vs_base"]) * 1.2)

    ax1.set_title("Luxury targeting efficiency on 2024 OOT test")
    ax1.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_top_regions(region_df: pd.DataFrame, out_path: Path) -> None:
    top = region_df.head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 6))
    ax.barh(top["region_label"], top["weighted_expected_premium_buyers_2026"], color="#1f4e79")
    ax.set_xlabel("Weighted expected premium buyers in 2026")
    ax.set_title("Top regions by premium trio demand")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_top_classes(class_df: pd.DataFrame, out_path: Path) -> None:
    top = class_df.head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 6))
    ax.barh(top["class_label"], top["weighted_expected_premium_buyers_2026"], color="#b85c38")
    ax.set_xlabel("Weighted expected premium buyers in 2026")
    ax.set_title("Top vehicle classes by premium trio demand")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_market_context(out_path: Path) -> None:
    labels = ["2025 domestic market", "2025 imported passenger", "2025 BMW+Mercedes"]
    values = [1677000, 307377, 145594]
    colors = ["#1f4e79", "#6aaed6", "#b85c38"]
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(labels, values, color=colors, width=0.58)
    ax.set_ylabel("Vehicles")
    ax.set_title("Korean market size and premium market floor")
    ax.spines[["top", "right"]].set_visible(False)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + max(values) * 0.02, f"{value:,.0f}", ha="center", va="bottom", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    configure_fonts()

    purchase_summary = load_json(MODELING_DIR / "predicted_2026_main_purchase_from_2025_summary.json")
    operating_df = pd.read_csv(MODELING_DIR / "operating_targeting_table_test2024.csv", encoding="utf-8-sig")
    brand_summary = pd.read_csv(MODELING_DIR / "predicted_2026_brand_from_2025_brand_summary.csv", encoding="utf-8-sig")
    region_df, class_df = load_region_premium_tables()

    plot_overall_vs_premium(
        purchase_summary,
        brand_summary,
        OUT_DIR / "chart_01_total_vs_premium.png",
    )
    plot_luxury_targeting(
        operating_df,
        OUT_DIR / "chart_02_luxury_targeting_efficiency.png",
    )
    plot_top_regions(
        region_df,
        OUT_DIR / "chart_03_top_regions_premium.png",
    )
    plot_top_classes(
        class_df,
        OUT_DIR / "chart_04_top_vehicle_classes_premium.png",
    )
    plot_market_context(
        OUT_DIR / "chart_05_market_context.png",
    )

    overall_table = pd.DataFrame(
        [
            {
                "metric": "Scoreable respondents (2025)",
                "value": purchase_summary["counts"]["rows_2025_scoreable"],
            },
            {
                "metric": "Weighted expected buyers (2026)",
                "value": round(purchase_summary["prediction_summary_2025"]["weighted_expected_purchasers_2026"], 1),
            },
            {
                "metric": "Weighted mean purchase probability",
                "value": round(purchase_summary["prediction_summary_2025"]["weighted_mean_pred_main_purchase_2026"], 4),
            },
            {
                "metric": "Top 10% mean purchase probability",
                "value": round(purchase_summary["prediction_summary_2025"]["weighted_top10_population_mean_probability"], 4),
            },
            {
                "metric": "Top 10% share of expected buyers",
                "value": round(purchase_summary["prediction_summary_2025"]["weighted_top10_population_share_of_expected_purchasers"], 4),
            },
            {
                "metric": "Top 30% share of expected buyers",
                "value": round(purchase_summary["prediction_summary_2025"]["weighted_top30_population_share_of_expected_purchasers"], 4),
            },
        ]
    )
    overall_table.to_csv(OUT_DIR / "table_01_overall_summary.csv", index=False, encoding="utf-8-sig")
    write_markdown_table(overall_table, OUT_DIR / "table_01_overall_summary.md")

    luxury_table = operating_df[operating_df["task"] == "luxury_conversion_1y"][
        ["coverage_pct", "precision_in_target", "lift_vs_base", "capture_rate"]
    ].copy()
    luxury_table["precision_in_target"] = luxury_table["precision_in_target"].round(4)
    luxury_table["lift_vs_base"] = luxury_table["lift_vs_base"].round(3)
    luxury_table["capture_rate"] = luxury_table["capture_rate"].round(4)
    luxury_table.to_csv(OUT_DIR / "table_02_luxury_targeting.csv", index=False, encoding="utf-8-sig")
    write_markdown_table(luxury_table, OUT_DIR / "table_02_luxury_targeting.md")

    region_out = region_df.head(10).copy()
    region_out.to_csv(OUT_DIR / "table_03_top_regions_premium.csv", index=False, encoding="utf-8-sig")
    write_markdown_table(region_out, OUT_DIR / "table_03_top_regions_premium.md")

    class_out = class_df.head(10).copy()
    class_out.to_csv(OUT_DIR / "table_04_top_vehicle_classes_premium.csv", index=False, encoding="utf-8-sig")
    write_markdown_table(class_out, OUT_DIR / "table_04_top_vehicle_classes_premium.md")

    market_table = pd.DataFrame(
        [
            {
                "metric": "2025 domestic vehicle market",
                "value": 1677000,
                "note": "KAMA domestic market estimate",
            },
            {
                "metric": "2026 domestic vehicle market forecast",
                "value": 1690000,
                "note": "KAMA market outlook",
            },
            {
                "metric": "2025 imported passenger registrations",
                "value": 307377,
                "note": "KAIDA annual registrations",
            },
            {
                "metric": "2025 BMW registrations",
                "value": 77127,
                "note": "KAIDA annual registrations",
            },
            {
                "metric": "2025 Mercedes-Benz registrations",
                "value": 68467,
                "note": "KAIDA annual registrations",
            },
            {
                "metric": "2025 BMW+Mercedes registrations",
                "value": 145594,
                "note": "8.7% of domestic market; 47.4% of imported passenger market",
            },
        ]
    )
    market_table.to_csv(OUT_DIR / "table_05_market_context.csv", index=False, encoding="utf-8-sig")
    write_markdown_table(market_table, OUT_DIR / "table_05_market_context.md")

    manifest = {
        "output_dir": str(OUT_DIR),
        "charts": [
            "chart_01_total_vs_premium.png",
            "chart_02_luxury_targeting_efficiency.png",
            "chart_03_top_regions_premium.png",
            "chart_04_top_vehicle_classes_premium.png",
            "chart_05_market_context.png",
        ],
        "tables": [
            "table_01_overall_summary.csv",
            "table_01_overall_summary.md",
            "table_02_luxury_targeting.csv",
            "table_02_luxury_targeting.md",
            "table_03_top_regions_premium.csv",
            "table_03_top_regions_premium.md",
            "table_04_top_vehicle_classes_premium.csv",
            "table_04_top_vehicle_classes_premium.md",
            "table_05_market_context.csv",
            "table_05_market_context.md",
        ],
    }
    (OUT_DIR / "article_assets_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
