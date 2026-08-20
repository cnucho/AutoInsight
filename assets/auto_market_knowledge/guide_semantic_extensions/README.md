# Guide Semantic Extensions

This folder extends the imported actor dictionary and behavior ontology for agency and autoguide use.

The original source dictionaries stay stable in:

- `consumer_market_actor_dictionary/`
- `consumer_market_behavior_ontology/`
- `automobile_attribute_dictionary/`

The files here add practical guide slots, lead states, barrier states, and actor-object fit rules that can evolve faster than the source ontology.

## Files

- `actor_attribute_extensions.csv`: added guide-ready actor attributes such as budget, financing, urgency, seating, safety, service priority, and trade-in readiness.
- `actor_value_extensions.csv`: value taxonomy for the added actor attributes.
- `behavior_concept_extensions.csv`: added behavior concepts such as awareness, shortlist rank, dealer engagement, lead state, switching, postponed purchase, financing behavior, and recommendation response.
- `behavior_phrase_extensions.csv`: phrase normalization seeds for the new behavior concepts.
- `expanded_actor_attribute_master.csv`: source actor attributes plus extension attributes.
- `expanded_actor_value_taxonomy.csv`: source actor values plus extension values.
- `expanded_behavior_concept_master.csv`: source behavior concepts plus extension concepts.
- `expanded_behavior_phrase_map.csv`: source behavior phrases plus extension phrases.
- `actor_object_fit_rules.csv`: rules connecting actor attributes to vehicle object fields for guide and analysis logic.
- `behavior_object_action_patterns.csv`: actor-behavior-object patterns for campaign and guide interpretation.
- `guide_slot_policy.csv`: when the guide should ask a slot, when to keep it optional, and what cautions apply.

## Use

For the guide or agency app, load the expanded files first. Keep the extension files separate if you need to inspect what was added beyond the stable imported ontology.

Strong defaults:

- Ask budget, timing, seating, charging, and service priority only when they affect the recommendation.
- Prefer explicit user input over inferred demographic proxies.
- Treat behavior concepts as state, intent, event, or conversation signals rather than flat labels.
- Use actor-object fit rules as prompts and filters, not as hard truth.
