from __future__ import annotations

import csv
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(r"d:\gitwork\CI-Auto-Insight-Engine")
OUT = ROOT / "deposit_package" / "automobile_purchase_conversion_survey_public_v1"


PUBLIC_FILES = [
    ("parsed_output/standard_data_dictionary.csv", "documentation/standard_data_dictionary.csv"),
    ("parsed_output/standard_data_dictionary.json", "documentation/standard_data_dictionary.json"),
    ("parsed_output/variable_value_labels_long.csv", "documentation/variable_value_labels_long.csv"),
    ("parsed_output/auto_column_mapping.csv", "documentation/auto_column_mapping.csv"),
    ("parsed_output/README.md", "documentation/upstream_parsed_output_readme.md"),
    ("parsed_output/modeling_assets/analysis_plan.md", "documentation/analysis_plan.md"),
    ("parsed_output/modeling_assets/panel_structure_summary.json", "data/panel_structure_summary.json"),
    ("parsed_output/modeling_assets/conversion_overall.csv", "data/conversion_overall.csv"),
    ("parsed_output/modeling_assets/conversion_by_year.csv", "data/conversion_by_year.csv"),
    ("parsed_output/modeling_assets/conversion_by_segment.csv", "data/conversion_by_segment.csv"),
    ("parsed_output/modeling_assets/model_variable_groups.json", "data/model_variable_groups.json"),
    ("parsed_output/modeling_assets/feature_uplift_oot_metrics.csv", "data/feature_uplift_oot_metrics.csv"),
    ("parsed_output/modeling_assets/feature_uplift_oot_summary.json", "data/feature_uplift_oot_summary.json"),
    ("parsed_output/modeling_assets/model_benchmark_oot_metrics.csv", "data/model_benchmark_oot_metrics.csv"),
    ("parsed_output/modeling_assets/model_benchmark_oot_summary.json", "data/model_benchmark_oot_summary.json"),
    ("parsed_output/modeling_assets/model_benchmark_oot_tuned_metrics.csv", "data/model_benchmark_oot_tuned_metrics.csv"),
    ("parsed_output/modeling_assets/model_benchmark_oot_tuned_comparison.csv", "data/model_benchmark_oot_tuned_comparison.csv"),
    ("parsed_output/modeling_assets/model_benchmark_oot_tuned_summary.json", "data/model_benchmark_oot_tuned_summary.json"),
    ("parsed_output/modeling_assets/model_benchmark_oot_calibrated_metrics.csv", "data/model_benchmark_oot_calibrated_metrics.csv"),
    ("parsed_output/modeling_assets/model_benchmark_oot_calibrated_comparison.csv", "data/model_benchmark_oot_calibrated_comparison.csv"),
    ("parsed_output/modeling_assets/model_benchmark_oot_calibration_reliability.csv", "data/model_benchmark_oot_calibration_reliability.csv"),
    ("parsed_output/modeling_assets/model_benchmark_oot_calibrated_summary.json", "data/model_benchmark_oot_calibrated_summary.json"),
    ("parsed_output/modeling_assets/operating_targeting_table_test2024.csv", "data/operating_targeting_table_test2024.csv"),
    ("parsed_output/modeling_assets/operating_targeting_table_summary.json", "data/operating_targeting_table_summary.json"),
    ("parsed_output/modeling_assets/minimal_feature_tradeoff.csv", "data/minimal_feature_tradeoff.csv"),
    ("parsed_output/modeling_assets/minimal_feature_recommendation.json", "data/minimal_feature_recommendation.json"),
    ("parsed_output/paper_draft/paper_fig1_pipeline.html", "figures/paper_fig1_pipeline.html"),
    ("parsed_output/paper_draft/paper_fig2_oot_timeline.html", "figures/paper_fig2_oot_timeline.html"),
    ("parsed_output/paper_draft/paper_fig3_performance_targeting.html", "figures/paper_fig3_performance_targeting.html"),
    ("scripts/parse_data_dictionary.py", "code/parse_data_dictionary.py"),
    ("scripts/prepare_auto_csv_assets.py", "code/prepare_auto_csv_assets.py"),
    ("scripts/build_followup_assets.py", "code/build_followup_assets.py"),
    ("scripts/build_analysis_plan_artifacts.py", "code/build_analysis_plan_artifacts.py"),
    ("scripts/evaluate_feature_uplift.py", "code/evaluate_feature_uplift.py"),
    ("scripts/run_main_luxury_models.py", "code/run_main_luxury_models.py"),
    ("scripts/tune_catboost_oot.py", "code/tune_catboost_oot.py"),
    ("scripts/calibrate_tuned_models.py", "code/calibrate_tuned_models.py"),
    ("scripts/build_operating_targeting_table.py", "code/build_operating_targeting_table.py"),
    ("scripts/recommend_minimal_features.py", "code/recommend_minimal_features.py"),
]


RESTRICTED_FILES = [
    ("auto.csv", "Respondent-year raw survey file; contains proprietary panel data and respondent-level records."),
    ("auto.sav", "Original SPSS file; proprietary panel data."),
    ("parsed_output/auto.parquet", "Row-level analysis-ready table; respondent-level records."),
    ("parsed_output/labeled_sample_300rows.csv", "Even a sample preserves respondent-level records and was excluded from the public package."),
    ("parsed_output/modeling_assets/scored_test2024_main_conversion.csv", "Row-level scores with respondent identifier IDX."),
    ("parsed_output/modeling_assets/scored_test2024_luxury_conversion.csv", "Row-level scores with respondent identifier IDX."),
]


README_TEXT = """# Automobile Purchase Conversion Survey: Public Deposit Package

## Overview

This package is a public-use deposit bundle prepared from a repeated automobile survey used in the paper on out-of-time prediction of purchase conversion. The package is designed for repository deposit and data-paper preparation.

It contains:

- English metadata and deposit documentation
- variable-level documentation and value-label tables
- public-use aggregated analysis tables used in the paper
- model evaluation outputs at the summary level
- reproducibility scripts for transforming and analyzing the restricted source data
- notes on restricted files that are not included in the public package

It does **not** contain the row-level respondent data used for modeling. Those files were excluded because the source survey is proprietary and contains respondent-level panel records that could raise contractual or re-identification concerns if released openly.

## Recommended Repository Strategy

- Public repository record:
  - Deposit this package as an openly accessible record with a DOI.
- Restricted companion record:
  - Deposit the respondent-level source and derived row-level files in a repository that supports restricted files and data use agreements.

Suitable general-purpose repositories for the restricted companion record include Dataverse or Zenodo, because both support public metadata with restricted file access.

## Package Structure

- `data/`: public-use aggregate tables and model summary outputs
- `documentation/`: dictionary files, code mapping, and study documentation
- `figures/`: HTML figures prepared for the paper
- `code/`: scripts used to produce the deposited derivative assets
- `metadata/`: machine-readable and human-readable metadata files

## Public-Use Scope

This package supports:

- understanding the survey structure
- reviewing variable definitions and labels
- reproducing paper tables and model-summary claims at the aggregate level
- preparing a data paper

This package does not support:

- re-estimating row-level models from scratch without access to the restricted data
- respondent-level reuse

## Citation Placeholder

Replace the metadata placeholders with the final author list, affiliation, repository DOI, and license before publication.
"""


ACCESS_TEXT = """# Access and Ethics Note

## Public files

The files in this public package are summary-level or documentation-level outputs that do not expose respondent-level records.

## Restricted files

The original survey data and respondent-level derived tables should be handled as restricted-access materials because:

- the survey was collected from a proprietary respondent panel
- some files preserve repeated respondent-level records across years
- some derived files retain the respondent identifier `IDX`
- contract, consent, and disclosure conditions should be reviewed before any open release

## Recommended access model for restricted files

- Repository metadata should remain public.
- Files should be restricted.
- Access should require a request, review, and a data use agreement.
- Users should agree not to attempt re-identification.
- Users should agree not to redistribute the restricted files.
- Users should cite the dataset and associated paper(s).
"""


DATA_PAPER_TEXT = """# Data Paper Draft

## Title

Automobile Purchase Intention and Conversion Survey, 2019-2025: A Repeated Respondent-Year Dataset for Out-of-Time Prediction of Vehicle Purchase Behavior

## Abstract

This data paper describes a repeated respondent-year automobile survey dataset collected annually from 2019 to 2025 and prepared for research on the relationship between stated purchase intention and subsequently observed vehicle purchasing behavior. The source survey was fielded through a proprietary consumer panel in South Korea and contains 674,658 respondent-year records from 406,787 unique respondents. The deposit package includes public-use documentation, variable dictionaries, code-label mappings, aggregate transition tables, model evaluation summaries, and reproducibility scripts derived from the restricted source data. The public package is paired conceptually with a restricted-access respondent-level dataset because the original files contain proprietary panel records and row-level identifiers. The dataset supports research on purchase intention, the intention-behavior gap, consumer segmentation, rare-event prediction, and temporally validated modeling with repeated survey data.

## Background and Summary

Survey-based purchase intention measures are widely used in consumer and public-opinion research, yet they are often criticized because stated intention does not map perfectly onto realized behavior. Repeated survey designs make it possible to evaluate that gap prospectively by linking a respondent's answers in year t to observed outcomes in year t+1 and beyond.

This dataset was assembled to support that purpose in the context of automobile purchasing. The underlying survey includes intention measures, intended product attributes, respondent profile variables, and subsequent observed purchase outcomes. The structure is especially useful for out-of-time validation because annual waves are available from 2019 through 2025 and respondent-year linkage is possible through a stable identifier.

## Methods

The raw survey files were standardized, deduplicated at the `IDX-YEAR` level, and linked across adjacent survey years. Public-use materials in this package were generated from the restricted source data using the scripts included in `code/`. The package documents variable definitions, value labels, panel structure, conversion summaries, feature-group design, benchmark model performance, probability-calibration summaries, and operating targeting tables.

## Data Records

The public deposit package contains four classes of records:

1. Documentation files describing variables, labels, and file provenance.
2. Aggregate summary tables for conversion outcomes and model performance.
3. Reproducibility scripts used to transform the restricted source data into the deposited derivative outputs.
4. Repository-ready metadata files for formal dataset publication.

The respondent-level source table and row-level scored outputs are not included in the public package. Those files should be deposited separately under restricted access if permissions allow.

## Technical Validation

Key validation checks documented in the package include:

- no duplicate `IDX-YEAR` records in the assembled repeated survey
- year coverage from 2019 through 2025
- panel structure summaries for repeat respondents
- out-of-time validation splits for model development
- benchmark discrimination and calibration summaries
- comparison of minimal-feature and full-feature models

## Usage Notes

Researchers can use the public package to understand the data structure, assess reuse potential, and reproduce published aggregate claims. Access to row-level reuse requires approval and the restricted companion files.

## Depositor Note

Before submission, replace placeholder author metadata, add repository DOI(s), finalize the data license, and state the exact institutional or contractual conditions governing restricted access.
"""


JOURNAL_REVIEW_TEXT = """# Repository and Data Journal Recommendations

## Recommended repository setup

### Preferred option

- Public record in Dataverse or Zenodo for this public-use package
- Restricted companion record for respondent-level files

### Why this is a good fit

- the present study is based on human respondent data
- the row-level source files are not appropriate for unrestricted open release
- public metadata plus restricted files is a practical compromise
- the current public package already contains enough documentation for discovery and review

## Journal assessment

### 1. Data in Brief

Assessment: strongest practical fit

Why:

- the journal publishes short data articles that describe and provide access to research data
- it accepts survey-based datasets and has dedicated survey-data guidance
- it allows repository-based access models where data are public or where a mechanism for access and a DUA are in place
- the package created here already resembles the structure expected for a concise data article

Main condition:

- the repository record must be finalized before submission
- the restricted companion record must state how qualified users can request access

### 2. Scientific Data

Assessment: possible, but more demanding

Why:

- the journal explicitly includes social sciences and publishes Data Descriptors
- it supports controlled-access human data when open release is not possible

Main risk:

- the journal expects a very strong repository and governance story for human data
- editors may require a clearer controlled-access workflow, ethics statement, and reviewer-access plan than some generalist data journals
- the paper would need a more fully developed Data Descriptor structure and probably stronger technical-validation detail

### 3. MDPI Data

Assessment: feasible fallback option

Why:

- the journal publishes Data Descriptors and explicitly includes finance, business, and economics applications
- it requires the linked dataset to be deposited before publication

Main risk:

- it is broader and less specifically tailored to survey-data governance than Data in Brief
- you would still need a clear repository/access statement for the restricted component

## Recommendation

If the goal is the highest practical chance of a smooth data-paper submission, start with **Data in Brief**.

If the goal is a more prominent dedicated data-journal venue and you can formalize the controlled-access process carefully, consider **Scientific Data**.

If you want a broad open-access venue for a linked dataset paper and are comfortable with that publisher ecosystem, **Data** is a workable alternative.
"""


RESTRICTED_TERMS_TEXT = """# Sample Restricted Access Terms

This is a draft template for repository terms of access. It should be reviewed by the data owner and, if needed, legal or ethics staff before use.

## Eligibility

Access may be granted to qualified researchers, analysts, or students under supervision for scholarly or non-commercial research purposes.

## Required information from the requester

- full name
- institutional affiliation
- contact email
- short project description
- requested files
- expected date range of use

## Conditions of use

- users may not attempt to identify or contact respondents
- users may not redistribute the restricted files
- users may use the data only for the approved project
- users must store the data securely
- users must cite the dataset and related papers
- users must report any suspected disclosure risk immediately

## Output checking

If required by the data owner, users must ensure that publications or public outputs do not reveal respondent identity or small-cell disclosure risks.

## Termination

Access may be revoked if the user violates the agreed conditions.
"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def build_metadata() -> dict:
    issued = datetime.now(timezone.utc).date().isoformat()
    return {
        "title": "Automobile Purchase Intention and Conversion Survey, 2019-2025 (Public Deposit Package)",
        "version": "1.0.0",
        "language": "en",
        "creators": [
            {
                "name": "REPLACE_WITH_FINAL_AUTHOR_NAME",
                "affiliation": "REPLACE_WITH_FINAL_AFFILIATION",
                "nameType": "Personal",
            }
        ],
        "publisher": "REPLACE_WITH_REPOSITORY_NAME",
        "publicationYear": issued[:4],
        "resourceType": {
            "resourceTypeGeneral": "Dataset",
            "resourceType": "Repeated survey data documentation and aggregate derivative dataset",
        },
        "description": (
            "Public-use deposit package for a repeated respondent-year automobile survey used to "
            "study out-of-time prediction of next-year vehicle purchase conversion. Includes "
            "documentation, aggregate analysis outputs, model summaries, and reproducibility scripts. "
            "Respondent-level source files are excluded from the public package and should be handled as restricted-access data."
        ),
        "keywords": [
            "automobile survey",
            "purchase intention",
            "purchase conversion",
            "repeated survey",
            "panel-like data",
            "behavioral prediction",
            "out-of-time validation",
            "South Korea",
            "survey methodology",
            "consumer research",
        ],
        "temporalCoverage": {
            "start": "2019",
            "end": "2025",
        },
        "spatialCoverage": "Republic of Korea",
        "subjects": [
            "Survey methodology",
            "Consumer behavior",
            "Automobile market research",
            "Predictive modeling",
        ],
        "accessRights": "Public-use derivative package; restricted access required for row-level source data.",
        "license": "REPLACE_WITH_FINAL_LICENSE",
        "relatedIdentifiers": [
            {
                "relationType": "IsSupplementTo",
                "identifier": "REPLACE_WITH_ARTICLE_DOI_IF_AVAILABLE",
                "identifierType": "DOI",
            }
        ],
        "fundingReferences": [
            {
                "funderName": "REPLACE_IF_APPLICABLE",
                "awardNumber": "",
                "awardTitle": "",
            }
        ],
        "methods": [
            "Annual repeated survey data collection",
            "Respondent-year linkage via stable respondent identifier",
            "Out-of-time train/validation/test design",
            "Aggregate derivation of conversion and model-performance outputs",
        ],
    }


def build_restricted_manifest() -> list[dict[str, str]]:
    rows = []
    for rel_path, reason in RESTRICTED_FILES:
        src = ROOT / rel_path
        rows.append(
            {
                "relative_path": rel_path,
                "exists_in_workspace": str(src.exists()),
                "size_bytes": str(src.stat().st_size if src.exists() else ""),
                "restriction_reason": reason,
            }
        )
    return rows


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)

    for src_rel, dst_rel in PUBLIC_FILES:
        src = ROOT / src_rel
        dst = OUT / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    write_text(OUT / "README.md", README_TEXT)
    write_text(OUT / "metadata" / "ACCESS_AND_ETHICS.md", ACCESS_TEXT)
    write_text(OUT / "metadata" / "DATA_PAPER_DRAFT.md", DATA_PAPER_TEXT)
    write_text(OUT / "metadata" / "REPOSITORY_AND_JOURNAL_RECOMMENDATIONS.md", JOURNAL_REVIEW_TEXT)
    write_text(OUT / "metadata" / "SAMPLE_RESTRICTED_ACCESS_TERMS.md", RESTRICTED_TERMS_TEXT)
    write_json(OUT / "metadata" / "dataset_metadata.json", build_metadata())

    restricted_rows = build_restricted_manifest()
    restricted_csv = OUT / "metadata" / "restricted_files_manifest.csv"
    restricted_csv.parent.mkdir(parents=True, exist_ok=True)
    with restricted_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["relative_path", "exists_in_workspace", "size_bytes", "restriction_reason"],
        )
        writer.writeheader()
        writer.writerows(restricted_rows)

    inventory_rows = []
    for path in sorted(p for p in OUT.rglob("*") if p.is_file()):
        inventory_rows.append(
            {
                "relative_path": str(path.relative_to(OUT)).replace("\\", "/"),
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
        )

    inventory_csv = OUT / "metadata" / "file_inventory.csv"
    with inventory_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["relative_path", "size_bytes", "sha256"])
        writer.writeheader()
        writer.writerows(inventory_rows)

    checksums = "\n".join(
        f"{row['sha256']}  {row['relative_path']}" for row in inventory_rows
    ) + "\n"
    write_text(OUT / "metadata" / "MANIFEST-SHA256.txt", checksums)

    summary = {
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "output_dir": str(OUT),
        "public_file_count": len(inventory_rows),
        "restricted_file_count": len(restricted_rows),
    }
    write_json(OUT / "metadata" / "build_summary.json", summary)

    print(OUT)


if __name__ == "__main__":
    main()
