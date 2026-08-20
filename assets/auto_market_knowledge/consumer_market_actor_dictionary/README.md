# Consumer Market Actor Dictionary

Editable actor-side dictionary for the Korea automobile market.

This package answers the question:

- `Who is the consumer, buyer, household decision maker, or likely target?`

It is not a vehicle taxonomy.
It is the human-side concept layer used alongside:

- `automobile_attribute_dictionary` for the vehicle object
- `consumer_market_behavior_ontology` for the action or behavioral state

## Design principle

The actor side is a hybrid:

- mostly an attribute dictionary
- partly a taxonomy for selected grouped values

In other words:

- age, region, income, and household structure are classical attributes
- some values under those attributes may still have hierarchy
- psychographic and mobility-style concepts may use controlled vocabularies rather than pure free text

## Example use cases

- define target buyer pools
- engineer features for purchase prediction
- standardize respondent profiles across surveys
- support agent prompts such as:
  - premium import intenders in Seoul metro with children
  - EV-curious first-time buyers in their 30s
  - executive sedan prospects with chauffeur-oriented usage

## Files

- `actor_attribute_master.csv`
  - actor-side dimensions
- `actor_value_taxonomy.csv`
  - value options and parent-child relations where useful
- `attribute_codebook.csv`
  - field definitions
- `schema.json`
  - machine-readable schema
