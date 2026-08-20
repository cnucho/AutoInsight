# Auto Market Knowledge Assets

This package is the consolidated automobile-market asset layer for `AutoInsight`.

It was moved from `ConsumerInsightCopilot` because the assets are Korea automobile market-specific and directly support automobile purchase conversion, brand/model prediction, agency activation, and future autoguide use cases.

## Package Layers

```text
auto_market_knowledge/
  automobile_attribute_dictionary/       # object layer: brands, models, aliases, trims
  consumer_market_actor_dictionary/      # actor layer: buyer, household, mobility, readiness attributes
  consumer_market_behavior_ontology/     # behavior layer: ownership, consideration, purchase intent/events
  reusable_ci_concepts/                  # absorbed stable CI concepts from ci-request-translator
  agency_autoguide/                      # operational layer for agency/autoguide apps
  guide_semantic_extensions/             # expanded guide-ready actor and behavior dictionaries
  docs/                                  # source notes from the original moved package
  asset_manifest.json                    # generated inventory, hashes, counts, validation summary
```

## Operating Model

- Keep the three source dictionaries CSV-first so analysts can maintain them in spreadsheets.
- Treat `asset_manifest.json` and `agency_autoguide/validation_report.md` as generated files.
- Keep stable IDs once downstream scripts, models, or app sessions use them.
- Put broad reusable CI language concepts in `reusable_ci_concepts`.
- Put auto-specific targeting, dialogue, and modeling rules in `agency_autoguide`.
- Put fast-moving guide slots, lead states, barrier states, and actor-object fit rules in `guide_semantic_extensions`.
- Treat `ci-auto-geusanca` as an upstream idea source for tri-state exploration, public-use app boundaries, temporal modeling, and longform construct strategy.

## Regeneration

Run from the repo root:

```powershell
python scripts\build_auto_market_knowledge_assets.py
```

The script validates primary keys, checks schema fields, verifies crosswalk references, writes generated CSVs, and refreshes the manifest.

## App Direction

The future agency/autoguide app should use:

- `agency_autoguide/concept_crosswalk.csv` to translate reusable CI concepts into local auto-market assets
- `agency_autoguide/targeting_segments.csv` for campaign and audience frames
- `agency_autoguide/feature_engineering_blueprint.csv` for modeling and derived variables
- `agency_autoguide/autoguide_dialogue_frames.csv` for conversational slot collection
- `agency_autoguide/questionnaire_variable_map_seed.csv` for survey/codebook integration
- `agency_autoguide/tri_state_model.csv` for desire / own-people / purchased query logic
- `agency_autoguide/public_use_app_field_map.csv` for safe public-use app fields
- `agency_autoguide/model_strategy_blueprint.csv` for conversion and brand-prediction deployment strategy
- `agency_autoguide/temporal_construct_registry.csv` and `agency_autoguide/item_construct_membership_seed.csv` for the item-measurement-construct-frame graph
- `guide_semantic_extensions/expanded_actor_attribute_master.csv` and `guide_semantic_extensions/expanded_behavior_concept_master.csv` for the guide-ready semantic backbone
- `guide_semantic_extensions/actor_object_fit_rules.csv`, `behavior_object_action_patterns.csv`, and `guide_slot_policy.csv` for recommendation and analysis logic
