from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


def normalize_code(value: Any) -> str | None:
    if pd.isna(value):
        return None
    if isinstance(value, str):
        text = value.strip()
        return text if text else None
    if isinstance(value, (int,)):
        return str(value)
    if isinstance(value, float):
        if pd.isna(value):
            return None
        if value.is_integer():
            return str(int(value))
        return str(value).strip()
    text = str(value).strip()
    return text if text else None


def read_csv_headers(csv_path: Path) -> list[str]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f))


def build_extended_dictionary(parsed_dir: Path, csv_headers: list[str]) -> pd.DataFrame:
    info_path = parsed_dir / "variable_info_2025_normalized.csv"
    value_labels_path = parsed_dir / "variable_value_labels_long.csv"

    info_df = pd.read_csv(info_path, encoding="utf-8-sig")
    values_df = pd.read_csv(value_labels_path, encoding="utf-8-sig")

    years_df = (
        values_df.groupby("variable_name", as_index=False)["year"]
        .agg(lambda s: ",".join(str(int(y)) for y in sorted(set(s.dropna().astype(int)))))
        .rename(columns={"variable_name": "column_name", "year": "value_label_years"})
    )

    info_for_merge = info_df.rename(columns={"variable_name_2025": "column_name"}).copy()
    info_for_merge = info_for_merge[
        ["column_name", "question_id", "variable_type", "remark", "variable_desc_2025"]
    ]

    def first_notna(series: pd.Series) -> Any:
        valid = series.dropna()
        if len(valid) == 0:
            return None
        return valid.iloc[0]

    info_for_merge = (
        info_for_merge.groupby("column_name", as_index=False)
        .agg(
            {
                "question_id": first_notna,
                "variable_type": first_notna,
                "remark": first_notna,
                "variable_desc_2025": first_notna,
            }
        )
    )

    csv_df = pd.DataFrame({"column_name": csv_headers})
    merged = (
        csv_df.merge(
            info_for_merge,
            on="column_name",
            how="left",
            indicator="_in_dict",
        )
        .merge(years_df, on="column_name", how="left")
    )

    merged["_in_info_sheet"] = merged["_in_dict"].eq("both")
    merged = merged.drop(columns=["_in_dict"])
    merged["has_value_labels"] = merged["value_label_years"].notna()
    merged["in_dictionary"] = merged["_in_info_sheet"] | merged["has_value_labels"]
    merged["source"] = "csv_only"
    merged.loc[merged["_in_info_sheet"], "source"] = "dictionary_2025_info_sheet"
    merged.loc[
        (~merged["_in_info_sheet"]) & merged["has_value_labels"],
        "source",
    ] = "dictionary_value_labels_only"
    merged = merged.drop(columns=["_in_info_sheet"])

    merged["special_role"] = "normal"
    merged.loc[merged["column_name"].eq("YEAR"), "special_role"] = "year"
    merged.loc[merged["column_name"].isin(["WT", "WT2"]), "special_role"] = "weight"
    merged.loc[merged["column_name"].isin(["IDX", "PHONEnPID"]), "special_role"] = "id_candidate"

    merged["notes"] = ""
    merged.loc[~merged["in_dictionary"], "notes"] = "Not found in 2025 dictionary sheet."
    merged.loc[
        merged["column_name"].isin(["YEAR", "WT", "WT2"]),
        "notes",
    ] = "Operational field from CSV (analysis control field)."

    columns = [
        "column_name",
        "source",
        "in_dictionary",
        "question_id",
        "variable_type",
        "remark",
        "variable_desc_2025",
        "has_value_labels",
        "value_label_years",
        "special_role",
        "notes",
    ]
    return merged[columns]


def build_label_maps(parsed_dir: Path) -> tuple[dict[tuple[str, int, str], str], dict[tuple[str, str], str]]:
    value_labels_path = parsed_dir / "variable_value_labels_long.csv"
    values_df = pd.read_csv(value_labels_path, encoding="utf-8-sig")

    year_map: dict[tuple[str, int, str], str] = {}
    fallback: dict[tuple[str, str], str] = {}

    for _, row in values_df.iterrows():
        var = str(row["variable_name"])
        code = normalize_code(row["code"])
        label = None if pd.isna(row["label"]) else str(row["label"])
        if code is None or label is None:
            continue

        year = int(row["year"]) if pd.notna(row["year"]) else None
        if year is not None:
            year_map[(var, year, code)] = label

        fallback_key = (var, code)
        if fallback_key not in fallback:
            fallback[fallback_key] = label

    return year_map, fallback


def pick_label_sample_variables(parsed_dir: Path, max_vars: int = 12) -> list[str]:
    mapping_path = parsed_dir / "auto_column_mapping.csv"
    mapping_df = pd.read_csv(mapping_path, encoding="utf-8-sig")
    candidates = mapping_df[
        (mapping_df["in_dictionary"] == True) & (mapping_df["has_value_labels"] == True)
    ]["column_name"].astype(str).tolist()

    if not candidates:
        return []

    usecols = ["YEAR"] + candidates
    preview = pd.read_csv("auto.csv", encoding="utf-8-sig", usecols=usecols, nrows=5000, low_memory=False)

    stats: list[tuple[str, int, float]] = []
    for col in candidates:
        s = preview[col]
        nunique = s.dropna().nunique()
        notnull_ratio = float(s.notna().mean())
        if 2 <= nunique <= 15 and notnull_ratio >= 0.05:
            stats.append((col, int(nunique), notnull_ratio))

    stats.sort(key=lambda x: (x[1], -x[2], x[0]))
    selected = [name for name, _, _ in stats[:max_vars]]

    if len(selected) < max_vars:
        remain = [c for c in candidates if c not in selected]
        selected.extend(remain[: max_vars - len(selected)])
    return selected[:max_vars]


def build_labeled_sample(parsed_dir: Path, sample_rows: int = 300) -> tuple[pd.DataFrame, list[str]]:
    year_map, fallback = build_label_maps(parsed_dir)
    selected_vars = pick_label_sample_variables(parsed_dir, max_vars=12)

    base_cols = ["IDX", "YEAR"]
    cols = [c for c in base_cols if c in read_csv_headers(Path("auto.csv"))]
    cols.extend([v for v in selected_vars if v not in cols])

    df = pd.read_csv(
        "auto.csv",
        encoding="utf-8-sig",
        usecols=cols,
        nrows=sample_rows,
        low_memory=False,
    )

    out = pd.DataFrame()
    if "IDX" in df.columns:
        out["IDX"] = df["IDX"]
    if "YEAR" in df.columns:
        out["YEAR"] = df["YEAR"]

    for var in selected_vars:
        if var not in df.columns:
            continue
        out[f"{var}_code"] = df[var]
        labels: list[str | None] = []
        for _, row in df[["YEAR", var]].iterrows():
            code = normalize_code(row[var])
            if code is None:
                labels.append(None)
                continue
            year = None
            try:
                year = int(float(row["YEAR"]))
            except Exception:
                year = None

            label = None
            if year is not None:
                label = year_map.get((var, year, code))
            if label is None:
                label = fallback.get((var, code))
            labels.append(label)
        out[f"{var}_label"] = labels

    return out, selected_vars


def main() -> None:
    base_dir = Path.cwd()
    parsed_dir = base_dir / "parsed_output"
    parsed_dir.mkdir(parents=True, exist_ok=True)

    csv_path = base_dir / "auto.csv"
    if not csv_path.exists():
        raise FileNotFoundError("auto.csv not found.")

    headers = read_csv_headers(csv_path)

    extended_dict_df = build_extended_dictionary(parsed_dir, headers)
    sample_df, selected_vars = build_labeled_sample(parsed_dir, sample_rows=300)

    dict_csv_path = parsed_dir / "standard_data_dictionary.csv"
    dict_json_path = parsed_dir / "standard_data_dictionary.json"
    sample_csv_path = parsed_dir / "labeled_sample_300rows.csv"
    summary_path = parsed_dir / "followup_assets_summary.json"

    extended_dict_df.to_csv(dict_csv_path, index=False, encoding="utf-8-sig")
    with dict_json_path.open("w", encoding="utf-8") as f:
        json.dump(
            extended_dict_df.to_dict(orient="records"),
            f,
            ensure_ascii=False,
            indent=2,
        )

    sample_df.to_csv(sample_csv_path, index=False, encoding="utf-8-sig")

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "outputs": {
            "standard_data_dictionary_csv": dict_csv_path.name,
            "standard_data_dictionary_json": dict_json_path.name,
            "labeled_sample_csv": sample_csv_path.name,
        },
        "counts": {
            "standard_dictionary_rows": int(len(extended_dict_df)),
            "csv_only_rows": int((extended_dict_df["source"] == "csv_only").sum()),
            "label_sample_rows": int(len(sample_df)),
            "label_sample_variable_count": int(len(selected_vars)),
        },
        "label_sample_variables": selected_vars,
    }
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("Follow-up assets created.")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
