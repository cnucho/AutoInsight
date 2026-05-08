from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.csv as pv
import pyarrow.parquet as pq


def read_csv_headers(csv_path: Path, encoding: str = "utf-8-sig") -> list[str]:
    with csv_path.open("r", encoding=encoding, newline="") as f:
        reader = csv.reader(f)
        return next(reader)


def load_dictionary_vars(dictionary_path: Path) -> set[str]:
    if not dictionary_path.exists():
        return set()
    with dictionary_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return set(data.keys())
    return set()


def load_value_label_years(value_labels_csv: Path) -> dict[str, list[int]]:
    if not value_labels_csv.exists():
        return {}
    df = pd.read_csv(value_labels_csv, encoding="utf-8-sig")
    if df.empty or "variable_name" not in df.columns or "year" not in df.columns:
        return {}

    out: dict[str, list[int]] = {}
    grouped = df.groupby("variable_name")["year"].unique()
    for var, years in grouped.items():
        cleaned = sorted([int(y) for y in years if pd.notna(y)])
        out[str(var)] = cleaned
    return out


def convert_csv_to_parquet_all_string(
    csv_path: Path,
    parquet_path: Path,
    encoding: str = "utf-8-sig",
    compression: str = "snappy",
) -> dict[str, Any]:
    headers = read_csv_headers(csv_path, encoding=encoding)
    col_types = {name: pa.string() for name in headers}

    read_options = pv.ReadOptions(
        use_threads=True,
        encoding=encoding,
        block_size=8 * 1024 * 1024,
    )
    parse_options = pv.ParseOptions(delimiter=",")
    convert_options = pv.ConvertOptions(
        check_utf8=False,
        strings_can_be_null=True,
        null_values=["", "NA", "NaN", "NULL", "null"],
        column_types=col_types,
    )

    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    reader = pv.open_csv(
        str(csv_path),
        read_options=read_options,
        parse_options=parse_options,
        convert_options=convert_options,
    )

    writer: pq.ParquetWriter | None = None
    row_count = 0
    batch_count = 0

    try:
        for batch in reader:
            table = pa.Table.from_batches([batch])
            if writer is None:
                writer = pq.ParquetWriter(
                    str(parquet_path),
                    table.schema,
                    compression=compression,
                )
            writer.write_table(table)
            row_count += batch.num_rows
            batch_count += 1
    finally:
        if writer is not None:
            writer.close()

    return {
        "row_count": row_count,
        "column_count": len(headers),
        "batch_count": batch_count,
        "parquet_path": str(parquet_path.resolve()),
    }


def build_column_mapping(
    headers: list[str],
    dictionary_vars: set[str],
    value_label_years: dict[str, list[int]],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for col in headers:
        years = value_label_years.get(col, [])
        rows.append(
            {
                "column_name": col,
                "in_dictionary": col in dictionary_vars,
                "has_value_labels": len(years) > 0,
                "value_label_years": ",".join(str(y) for y in years),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    base_dir = Path.cwd()
    parsed_dir = base_dir / "parsed_output"
    parsed_dir.mkdir(parents=True, exist_ok=True)

    csv_path = base_dir / "auto.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    dictionary_path = parsed_dir / "data_dictionary.json"
    value_labels_path = parsed_dir / "variable_value_labels_long.csv"
    parquet_path = parsed_dir / "auto.parquet"
    mapping_path = parsed_dir / "auto_column_mapping.csv"
    summary_path = parsed_dir / "auto_assets_summary.json"

    headers = read_csv_headers(csv_path)
    dictionary_vars = load_dictionary_vars(dictionary_path)
    value_label_years = load_value_label_years(value_labels_path)

    parquet_result = convert_csv_to_parquet_all_string(csv_path, parquet_path)

    mapping_df = build_column_mapping(headers, dictionary_vars, value_label_years)
    mapping_df.to_csv(mapping_path, index=False, encoding="utf-8-sig")

    matched = sorted(set(headers) & dictionary_vars)
    only_csv = sorted(set(headers) - dictionary_vars)
    only_dictionary = sorted(dictionary_vars - set(headers))

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "input_csv": csv_path.name,
        "outputs": {
            "parquet": parquet_path.name,
            "column_mapping_csv": mapping_path.name,
        },
        "counts": {
            "rows": parquet_result["row_count"],
            "columns": parquet_result["column_count"],
            "parquet_batches": parquet_result["batch_count"],
            "csv_columns_in_dictionary": len(matched),
            "csv_columns_only": len(only_csv),
            "dictionary_only": len(only_dictionary),
        },
        "samples": {
            "csv_columns_only_top20": only_csv[:20],
            "dictionary_only_top20": only_dictionary[:20],
        },
    }

    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("Auto CSV assets prepared.")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
