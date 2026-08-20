# Agency Strategy Guide MVP

This is a static MVP showing how the AutoInsight semantic assets become an explainable agency strategy guide.

Open:

```text
agency_strategy_guide/index.html
```

Regenerate the app data after asset edits:

```powershell
python scripts\build_auto_market_knowledge_assets.py
python scripts\build_agency_strategy_guide_data.py
```

## What It Demonstrates

- Actor attributes from `guide_semantic_extensions/expanded_actor_attribute_master.csv`
- Behavior concepts from `guide_semantic_extensions/expanded_behavior_concept_master.csv`
- Vehicle object matching from `automobile_attribute_dictionary/model_master.csv`
- Fit rules from `guide_semantic_extensions/actor_object_fit_rules.csv`
- Actor-behavior-object action patterns from `guide_semantic_extensions/behavior_object_action_patterns.csv`
- Slot policy from `guide_semantic_extensions/guide_slot_policy.csv`

## MVP Guide Modes

- Current strategy: explain the selected preset campaign cell.
- Target fixed: hold one vehicle model constant and simulate likely actors, behaviors, questions, and actions.
- Actor fixed: hold one actor attribute constant and simulate likely behavior concepts and vehicle targets.

## Dictionary Utility Demo

- Dictionary Explorer: shows actor attributes, behavior concepts, and automobile fields as reusable semantic assets.
- Ranking Application: applies those dictionaries to a semantic ranking demo, without claiming real market share or survey rank.
- Evidence Trail: each guide/ranking result points back to dictionary IDs, guide slots, fit rules, and behavior-object patterns.

The app is intentionally local and static. It does not use respondent-level raw data.
