# AutoInsight

AutoInsight is the source-of-truth workspace for Korea automobile market intelligence assets, purchase-conversion modeling, and future agency/autoguide applications.

## Asset Home

The main reusable asset package is:

```text
assets/auto_market_knowledge/
```

It contains:

- vehicle object dictionary: brands, models, aliases, trims
- consumer actor dictionary: profile, household, mobility, readiness, and price attributes
- behavior ontology: ownership, consideration, purchase intent, and purchase events
- reusable CI concept seed absorbed from `ci-request-translator`
- agency/autoguide layer for targeting segments, dialogue frames, feature engineering, and questionnaire mapping

Regenerate manifests and validation reports after asset edits:

```powershell
python scripts\build_auto_market_knowledge_assets.py
```

The builder does not require restricted raw survey files.

## Agency Strategy Guide MVP

The first local guide prototype lives here:

```text
agency_strategy_guide/index.html
```

It demonstrates the initial agency/autoguide loop:

- actor attribute dictionary signals define the target and missing slots
- behavior concept extensions define intent, barrier, switch, and shopping states
- automobile object dictionary fields filter suitable model examples
- fit rules and behavior-object action patterns turn the semantic match into next-best actions

Regenerate its static data bundle after semantic asset edits:

```powershell
python scripts\build_agency_strategy_guide_data.py
```

## Boundaries

- `AutoInsight` owns automobile-market assets and prediction-oriented dictionaries.
- `ci-request-translator` remains the reusable CI language-normalization package.
- Consumer Insight apps should consume these assets rather than maintain separate automobile dictionaries.

## Existing Modeling Work

The existing scripts continue to support automobile purchase intention, conversion, and brand prediction workflows. Large proprietary survey files and generated model outputs remain excluded by `.gitignore`.
