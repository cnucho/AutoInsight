# Consumer Market Behavior Ontology

Editable behavior-side ontology for the Korea automobile market.

This package answers the question:

- `What is the consumer doing, has done, or wants to do?`

This is not just a simple attribute dictionary.
Behavior needs hierarchy, time direction, and semantic normalization.

## Why behavior is an ontology

Vehicle attributes are mostly object properties.
Actor attributes are mostly profile dimensions.
Behavior is different because it needs:

- parent and child action concepts
- tense and time-window meaning
- state vs event distinction
- normalization of many survey phrasings into one canonical concept

For example:

- `owns`
- `has owned since before this year`
- `purchased this year`
- `plans to purchase within 1 year`

These are not merely values of one flat field.
They are related but distinct market actions or states.

## Core use case

Use with actor and object layers to form:

- `actor -> behavior -> object`

Examples:

- Seoul family household -> plans_to_purchase_within_1y -> Kia Carnival
- Premium import intender -> purchased_this_year -> BMW 5 Series
- Existing owner -> owns_since_before_current_year -> Hyundai Grandeur

## Files

- `behavior_concept_master.csv`
  - canonical action and state concepts
- `behavior_phrase_map.csv`
  - alternative phrasings and survey wording variants
- `attribute_codebook.csv`
  - field definitions
- `schema.json`
  - machine-readable schema
