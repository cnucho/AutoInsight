from __future__ import annotations

import csv
import gzip
import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd


ROOT = Path(r"d:\gitwork\CI-Auto-Insight-Engine")
OUT = ROOT / "deposit_package" / "automobile_purchase_linked_public_use_v1"
DATA_FILE = OUT / "automobile_purchase_linked_public_use.csv.gz"
METADATA_FILE = OUT / "dataverse_metadata.json"
UPLOAD_TEXT_FILE = OUT / "dataverse_upload_text.md"
CODEBOOK_FILE = OUT / "public_use_codebook.csv"
STUDY_ID_SALT = "automobile_purchase_linked_public_use_v1"

SOURCE_COLUMNS = [
    "IDX",
    "YEAR",
    "Q1901",
    "Q190202",
    "Q190204",
    "Q190208",
    "Q190210",
    "Q191102",
    "Q191110",
    "DQ04",
    "DQ05",
    "DQ08",
    "DQ0801",
    "DEMO02",
    "DEMO08",
    "DEMO09",
    "B",
    "Q01010110",
]

PUBLIC_COLUMN_INFO = [
    ("study_id", "Derived", "string", "Synthetic respondent identifier generated for public release; not linkable back to the original panel ID."),
    ("year", "Derived", "integer code", "Survey year for the current respondent-year record."),
    ("survey_year_count", "Derived", "integer code", "Number of survey years in which the same respondent appears in the restricted source data."),
    ("purchase_intention_code", "Q1901", "integer code", "Current-wave purchase intention code from Q1901."),
    ("top_choice_segment_code", "Q190202", "integer code", "Current-wave first-choice segment code from Q190202."),
    ("top_choice_body_type_code", "Q190204", "integer code", "Current-wave first-choice body-type code from Q190204."),
    ("top_choice_import_status_code", "Q190208", "integer code", "Current-wave first-choice domestic/import code from Q190208."),
    ("top_choice_import_tier_code", "Q190210", "integer code", "Current-wave first-choice public/luxury import code from Q190210."),
    ("second_choice_segment_code", "Q191102", "integer code", "Current-wave second-choice segment code from Q191102."),
    ("second_choice_import_tier_code", "Q191110", "integer code", "Current-wave second-choice public/luxury import code from Q191110."),
    ("family_stage_code", "DQ04", "integer code", "Current-wave household/family stage code from DQ04."),
    ("housing_type_code", "DQ05", "integer code", "Current-wave housing-type code from DQ05."),
    ("household_income_code_dq", "DQ08", "integer code", "Current-wave household income code from DQ08."),
    ("personal_income_code", "DQ0801", "integer code", "Current-wave personal income code from DQ0801."),
    ("age_group_code", "DEMO02", "integer code", "Current-wave age-group code from DEMO02."),
    ("household_income_code_demo", "DEMO08", "integer code", "Current-wave household income code from DEMO08."),
    ("region_code", "DEMO09", "integer code", "Current-wave broad region code from DEMO09."),
    ("main_conversion_1y", "Derived", "integer code", "Binary target for whether a purchase is observed in the next survey year."),
    ("luxury_conversion_1y", "Derived", "integer code", "Binary target for whether a luxury purchase is observed in the next survey year when the luxury/public status is observed."),
    ("luxury_conversion_observed_1y", "Derived", "integer code", "Indicator for whether the next-year luxury/public status needed to define luxury_conversion_1y is observed."),
]

UPLOAD_TEXT = """# Dataverse Upload Text

## Title

Automobile Purchase Linked Public-Use Dataset, 2019-2024

## Description

De-identified linked respondent-year dataset derived from a repeated automobile survey conducted in South Korea. The file retains only records with a valid current-wave purchase-intention response and an adjacent next-year observation, assigns a deterministic synthetic `study_id` in place of the original proprietary panel identifier, and keeps only a minimal analytic variable set for one-year purchase-conversion analysis.

The release contains 102,265 respondent-year observations from 57,622 de-identified respondents and covers survey years 2019-2024.

## Suggested Keywords

- purchase intention
- automobile survey
- linked survey data
- public-use dataset
- South Korea
- consumer behavior
- survey methodology

## Notes

- Upload the compressed data file `automobile_purchase_linked_public_use.csv.gz`.
- Use the metadata in `dataverse_metadata.json`.
- Add the codebook `public_use_codebook.csv` as a companion file.
- Replace any remaining placeholders in the metadata before publication.
"""


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def build_study_id_map(idx_values: pd.Series) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for idx in idx_values.dropna().astype(int).drop_duplicates().tolist():
        digest = hashlib.sha256(f"{STUDY_ID_SALT}:{idx}".encode("utf-8")).hexdigest()
        mapping[idx] = f"APS{digest[:12].upper()}"
    return mapping


def build_dataset() -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(ROOT / "auto.csv", usecols=SOURCE_COLUMNS, low_memory=False)
    for col in SOURCE_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.drop_duplicates(["IDX", "YEAR"]).sort_values(["IDX", "YEAR"]).copy()
    df["survey_year_count"] = df.groupby("IDX")["YEAR"].transform("size")

    future = df[["IDX", "YEAR", "B", "Q01010110"]].copy()
    future["YEAR"] = future["YEAR"] - 1
    future = future.rename(columns={"B": "next_B", "Q01010110": "next_Q01010110"})

    linked = df.merge(future, on=["IDX", "YEAR"], how="left")
    linked = linked[
        linked["next_B"].notna()
        & linked["Q1901"].isin([1, 2, 3])
        & linked["YEAR"].between(2019, 2024)
    ].copy()

    id_map = build_study_id_map(linked["IDX"])
    linked["study_id"] = linked["IDX"].astype(int).map(id_map)
    linked["main_conversion_1y"] = (linked["next_B"] == 1).astype(int)
    linked["luxury_conversion_observed_1y"] = linked["next_Q01010110"].isin([1, 2]).astype(int)
    linked["luxury_conversion_1y"] = pd.NA
    observed = linked["luxury_conversion_observed_1y"] == 1
    linked.loc[observed, "luxury_conversion_1y"] = (
        (linked.loc[observed, "next_B"] == 1) & (linked.loc[observed, "next_Q01010110"] == 2)
    ).astype(int)

    public = pd.DataFrame(
        {
            "study_id": linked["study_id"],
            "year": linked["YEAR"].astype("Int64"),
            "survey_year_count": linked["survey_year_count"].astype("Int64"),
            "purchase_intention_code": linked["Q1901"].astype("Int64"),
            "top_choice_segment_code": linked["Q190202"].astype("Int64"),
            "top_choice_body_type_code": linked["Q190204"].astype("Int64"),
            "top_choice_import_status_code": linked["Q190208"].astype("Int64"),
            "top_choice_import_tier_code": linked["Q190210"].astype("Int64"),
            "second_choice_segment_code": linked["Q191102"].astype("Int64"),
            "second_choice_import_tier_code": linked["Q191110"].astype("Int64"),
            "family_stage_code": linked["DQ04"].astype("Int64"),
            "housing_type_code": linked["DQ05"].astype("Int64"),
            "household_income_code_dq": linked["DQ08"].astype("Int64"),
            "personal_income_code": linked["DQ0801"].astype("Int64"),
            "age_group_code": linked["DEMO02"].astype("Int64"),
            "household_income_code_demo": linked["DEMO08"].astype("Int64"),
            "region_code": linked["DEMO09"].astype("Int64"),
            "main_conversion_1y": linked["main_conversion_1y"].astype("Int64"),
            "luxury_conversion_1y": linked["luxury_conversion_1y"].astype("Int64"),
            "luxury_conversion_observed_1y": linked["luxury_conversion_observed_1y"].astype("Int64"),
        }
    )

    summary = {
        "recordCount": int(len(public)),
        "uniqueRespondents": int(public["study_id"].nunique()),
        "yearStart": int(public["year"].min()),
        "yearEnd": int(public["year"].max()),
    }
    return public, summary


def build_metadata(summary: dict) -> dict:
    return {
        "title": "Automobile Purchase Linked Public-Use Dataset, 2019-2024",
        "author": "REPLACE_WITH_FINAL_AUTHOR_NAME",
        "affiliation": "REPLACE_WITH_FINAL_AFFILIATION",
        "contact": "REPLACE_WITH_CONTACT_EMAIL",
        "description": (
            "De-identified linked respondent-year dataset derived from a repeated automobile survey. "
            "The file retains only records with an adjacent next-year observation and a valid "
            "purchase-intention response, assigns a deterministic synthetic study_id, and includes "
            "a minimal predictor set plus one-year conversion targets."
        ),
        "subject": "Social Sciences",
        "keywords": [
            "purchase intention",
            "automobile survey",
            "linked survey data",
            "public-use dataset",
            "South Korea",
            "consumer behavior",
            "survey methodology",
        ],
        "producer": "Consumer Insight",
        "productionDate": "REPLACE_WITH_FINAL_PRODUCTION_DATE",
        "language": "English",
        "license": "REPLACE_WITH_FINAL_LICENSE",
        "relatedPublication": "REPLACE_WITH_RELATED_ARTICLE_DOI_IF_AVAILABLE",
        "recordCount": summary["recordCount"],
        "uniqueRespondents": summary["uniqueRespondents"],
        "yearStart": summary["yearStart"],
        "yearEnd": summary["yearEnd"],
    }


def write_dataset_csv_gz(df: pd.DataFrame, path: Path) -> None:
    with gzip.open(path, "wt", newline="", encoding="utf-8") as gz:
        df.to_csv(gz, index=False)


def write_codebook(path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["public_variable_name", "source_variable", "data_type", "description"])
        writer.writerows(PUBLIC_COLUMN_INFO)


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    public, summary = build_dataset()
    write_dataset_csv_gz(public, DATA_FILE)
    write_json(METADATA_FILE, build_metadata(summary))
    UPLOAD_TEXT_FILE.write_text(UPLOAD_TEXT, encoding="utf-8")
    write_codebook(CODEBOOK_FILE)

    print(OUT)


if __name__ == "__main__":
    main()
