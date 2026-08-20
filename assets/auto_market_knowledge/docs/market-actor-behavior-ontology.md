# Market Actor-Behavior-Object Ontology

This project now has a three-layer market concept structure:

1. `actor`: who the consumer or buyer is
2. `behavior`: what the actor does, did, or intends to do
3. `object`: which vehicle, brand, model, or trim the behavior points to

## Package locations

- `assets/auto_market_knowledge/consumer_market_actor_dictionary`
- `assets/auto_market_knowledge/consumer_market_behavior_ontology`
- `assets/auto_market_knowledge/automobile_attribute_dictionary`

## Recommended naming

The three layers should not all be called the same thing.

- `actor` is best described as an `attribute dictionary`
- `object` is best described as an `attribute dictionary` or `market object dictionary`
- `behavior` is best described as an `ontology` or `concept hierarchy`

So the full system is best described as a:

- `market actor-behavior-object ontology`

or more simply:

- `automobile market concept system`

## Why they differ

### Actor

The actor side is mostly flat or lightly hierarchical.
It contains profile dimensions such as:

- age
- region
- housing type
- life stage
- purchase role
- powertrain readiness

These are mostly attributes, even if some values have hierarchy.

### Behavior

The behavior side needs a parent-child semantic structure.
For example:

- `purchase_intent`
  - `plans_to_purchase_within_1y`
    - `plans_to_purchase_within_6m`
    - `plans_to_purchase_within_3m`

and:

- `ownership_state`
  - `owns_currently`
    - `owns_since_before_current_year`
    - `newly_acquired_current_year`

This is not just one flat variable list.
It is a concept hierarchy with time and meaning.

### Object

The object side is the vehicle universe:

- brand
- model
- trim
- powertrain
- market position

This side has more structural dependence because model belongs to brand and trim belongs to model.

## Practical grammar

The ontology can be used like a grammar:

- `who -> does what -> to what`

Examples:

- `metro family household -> plans_to_purchase_within_1y -> Kia Carnival`
- `premium import intender -> purchased_this_year -> BMW 5 Series`
- `executive user -> owns_since_before_current_year -> Genesis G80`

## Modeling implication

For modeling and targeting:

- actor attributes become profile features
- behavior ontology defines target labels or funnel states
- object dictionary provides the market object being predicted or targeted

This is a cleaner frame than forcing all three into one attribute table.
