from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import pyreadstat


@dataclass
class InputFiles:
    sav_file: Path
    xlsx_file: Path


def find_input_files(base_dir: Path) -> InputFiles:
    sav_files = sorted(base_dir.glob("*.sav"))
    xlsx_files = sorted(base_dir.glob("*.xlsx"))

    if len(sav_files) != 1 or len(xlsx_files) != 1:
        raise RuntimeError(
            "Expected exactly 1 .sav file and 1 .xlsx file in the working directory."
        )

    return InputFiles(sav_file=sav_files[0], xlsx_file=xlsx_files[0])


def normalize_text(value: Any) -> str | None:
    if pd.isna(value):
        return None
    text = str(value).strip()
    return text if text else None


def normalize_code(value: Any) -> str | None:
    if pd.isna(value):
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    return str(value).strip()


def parse_variable_info(xlsx_file: Path) -> pd.DataFrame:
    df = pd.read_excel(xlsx_file, sheet_name="변수 정보")
    expected_cols = ["NO", "문항번호", "변수정보", "비고", "2025 기준 변수", "Unnamed: 5"]
    missing = [col for col in expected_cols if col not in df.columns]
    if missing:
        raise RuntimeError(f"'변수 정보' sheet is missing expected columns: {missing}")

    out = df.rename(
        columns={
            "NO": "no",
            "문항번호": "question_id",
            "변수정보": "variable_type",
            "비고": "remark",
            "2025 기준 변수": "variable_name_2025",
            "Unnamed: 5": "variable_desc_2025",
        }
    ).copy()

    out["row_index"] = range(1, len(out) + 1)
    for col in ["question_id", "variable_type", "remark"]:
        out[col] = out[col].ffill()

    for col in [
        "no",
        "question_id",
        "variable_type",
        "remark",
        "variable_name_2025",
        "variable_desc_2025",
    ]:
        out[col] = out[col].map(normalize_text)

    out = out[out["variable_name_2025"].notna()].reset_index(drop=True)
    return out


def extract_year_blocks(raw_df: pd.DataFrame) -> list[tuple[int, int]]:
    year_blocks: list[tuple[int, int]] = []
    first_row = raw_df.iloc[0]

    for col_idx, value in enumerate(first_row):
        if pd.isna(value):
            continue
        year: int | None = None
        if isinstance(value, (int, float)) and 1900 <= int(value) <= 2100:
            year = int(value)
        else:
            text = str(value).strip()
            if text.isdigit():
                y = int(text)
                if 1900 <= y <= 2100:
                    year = y
        if year is not None:
            year_blocks.append((year, col_idx))

    if not year_blocks:
        raise RuntimeError("No year blocks found in '변수값 정보' sheet.")
    return year_blocks


def parse_variable_values(xlsx_file: Path) -> pd.DataFrame:
    raw = pd.read_excel(xlsx_file, sheet_name="변수값 정보", header=None)
    year_blocks = extract_year_blocks(raw)
    all_rows: list[pd.DataFrame] = []

    for year, start_col in year_blocks:
        if start_col + 2 >= raw.shape[1]:
            continue
        block = raw.iloc[2:, [start_col, start_col + 1, start_col + 2]].copy()
        block.columns = ["variable_name", "code", "label"]
        block["variable_name"] = block["variable_name"].ffill()

        block["variable_name"] = block["variable_name"].map(normalize_text)
        block["code"] = block["code"].map(normalize_code)
        block["label"] = block["label"].map(normalize_text)
        block["year"] = year

        block = block[block["variable_name"].notna()]
        block = block[~(block["code"].isna() & block["label"].isna())]
        all_rows.append(block)

    out = pd.concat(all_rows, ignore_index=True)
    out = out[["year", "variable_name", "code", "label"]]
    out = out.drop_duplicates().sort_values(
        ["year", "variable_name", "code", "label"], kind="stable"
    )
    out = out.reset_index(drop=True)
    return out


def build_data_dictionary_json(
    variable_info_df: pd.DataFrame, variable_values_df: pd.DataFrame
) -> dict[str, Any]:
    variable_names = sorted(
        set(variable_info_df["variable_name_2025"].dropna().tolist())
        | set(variable_values_df["variable_name"].dropna().tolist())
    )

    result: dict[str, Any] = {}
    for var_name in variable_names:
        info_rows = variable_info_df[
            variable_info_df["variable_name_2025"] == var_name
        ][
            [
                "question_id",
                "variable_type",
                "remark",
                "variable_desc_2025",
            ]
        ]
        value_rows = variable_values_df[variable_values_df["variable_name"] == var_name]

        labels_by_year: dict[str, list[dict[str, str | None]]] = {}
        if not value_rows.empty:
            for year in sorted(value_rows["year"].dropna().unique().tolist()):
                yr_df = value_rows[value_rows["year"] == year]
                labels = (
                    yr_df[["code", "label"]]
                    .drop_duplicates()
                    .sort_values(["code", "label"], kind="stable")
                    .to_dict(orient="records")
                )
                labels_by_year[str(year)] = labels

        result[var_name] = {
            "variable_info_2025": info_rows.to_dict(orient="records"),
            "value_labels_by_year": labels_by_year,
        }
    return result


def parse_sav_metadata(sav_file: Path) -> dict[str, Any]:
    status: dict[str, Any] = {
        "file_name": sav_file.name,
        "file_size_bytes": sav_file.stat().st_size,
        "attempted_at": datetime.now().isoformat(timespec="seconds"),
    }

    try:
        _, meta = pyreadstat.read_sav(str(sav_file), metadataonly=True)
        status.update(
            {
                "success": True,
                "row_count": meta.number_rows,
                "column_count": len(meta.column_names),
                "column_names_preview": meta.column_names[:50],
            }
        )
    except Exception as exc:  # noqa: BLE001
        status.update(
            {
                "success": False,
                "error_type": type(exc).__name__,
                "error_message": str(exc),
            }
        )

    return status


def main() -> None:
    base_dir = Path.cwd()
    output_dir = base_dir / "parsed_output"
    output_dir.mkdir(parents=True, exist_ok=True)

    files = find_input_files(base_dir)

    variable_info_df = parse_variable_info(files.xlsx_file)
    variable_values_df = parse_variable_values(files.xlsx_file)
    dictionary = build_data_dictionary_json(variable_info_df, variable_values_df)
    sav_status = parse_sav_metadata(files.sav_file)

    variable_info_path = output_dir / "variable_info_2025_normalized.csv"
    variable_values_path = output_dir / "variable_value_labels_long.csv"
    dictionary_json_path = output_dir / "data_dictionary.json"
    sav_status_path = output_dir / "sav_parse_status.json"
    summary_path = output_dir / "parse_summary.json"

    variable_info_df.to_csv(variable_info_path, index=False, encoding="utf-8-sig")
    variable_values_df.to_csv(variable_values_path, index=False, encoding="utf-8-sig")

    with dictionary_json_path.open("w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)

    with sav_status_path.open("w", encoding="utf-8") as f:
        json.dump(sav_status, f, ensure_ascii=False, indent=2)

    summary = {
        "input_files": {
            "sav": files.sav_file.name,
            "xlsx": files.xlsx_file.name,
        },
        "outputs": {
            "variable_info_csv": variable_info_path.name,
            "variable_value_labels_csv": variable_values_path.name,
            "data_dictionary_json": dictionary_json_path.name,
            "sav_parse_status_json": sav_status_path.name,
        },
        "counts": {
            "variable_info_rows": int(len(variable_info_df)),
            "value_label_rows": int(len(variable_values_df)),
            "dictionary_variables": int(len(dictionary)),
        },
        "sav_parse_success": bool(sav_status.get("success", False)),
    }
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("Parsing completed.")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
