# Agency and Autoguide Layer

This folder turns the underlying auto-market dictionaries into an operational layer for two future products:

- agency workflows: campaign briefs, target segments, message tests, conquest/defense strategy
- autoguide workflows: vehicle-fit conversations, shortlist comparison, cautious recommendations

## Files

- `concept_crosswalk.csv`: maps absorbed CI concepts to actor, behavior, and object assets.
- `targeting_segments.csv`: reusable high-level market segments for campaign and guide logic.
- `feature_engineering_blueprint.csv`: model-ready feature definitions and validation rules.
- `autoguide_dialogue_frames.csv`: slot-collection frames and claim limits for guide conversations.
- `questionnaire_variable_map_seed.csv`: seed mapping from known AutoInsight survey variables to canonical concepts.
- `tri_state_model.csv`: desire / own-people / purchased state model absorbed from `ci-auto-geusanca`.
- `public_use_app_field_map.csv`: public-use linked dataset fields used by the tri-state app, mapped to concepts.
- `model_strategy_blueprint.csv`: compact deployment strategy for main conversion, luxury conversion, and brand prediction.
- `temporal_construct_registry.csv`: construct-score registry inspired by the CEO longform construct strategy branch.
- `item_construct_membership_seed.csv`: seed many-to-many item/frame/construct relationships.
- `validation_report.md`: generated validation summary.

## Rules

- User-facing guide output should not overstate prediction or causality.
- Agency recommendations should carry a recommendation strength: act, test, monitor, or do not claim.
- Inferred sensitive or proxy attributes should stay internal unless explicitly supplied and policy allows use.
- Pricing fields are market bands, not transactional quotes.
- Safety and quality claims require external evidence beyond these dictionaries.
- Long-running survey assets should connect item, measurement, construct, and frame rather than assuming one variable name has one permanent meaning.
- The guide should import `../guide_semantic_extensions/guide_slot_policy.csv` before asking users for more information; slot collection should stay purposeful.
