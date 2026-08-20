# Automobile Attribute Dictionary

Editable Korea-market automobile dictionary for:

- car purchase prediction feature engineering
- brand and model normalization from survey text or coded responses
- automobile Q&A / guide-agent grounding
- targeting, competitive-set mapping, and premium-market analytics

## Market scope

This package is not limited to Korean-made cars.
It is designed for the Korean automobile market and should include:

- domestic passenger vehicle brands
- imported passenger vehicle brands sold and compared in Korea
- mainstream and premium lineups
- ICE, HEV, PHEV, and EV nameplates

## Design principles

- `CSV-first`: business users can edit in Excel.
- `Market-centered`: coverage is based on cars used and purchased in Korea.
- `Model-centered`: the core entity is the vehicle model, with trim extensions where needed.
- `Stable ids`: each brand and model has a canonical id for downstream ML and agent systems.
- `Objective + analytic attributes`: factual specs and business segmentation fields live together.

## Files

- `brand_master.csv`
  - canonical Korea-market brand list
- `model_master.csv`
  - one row per canonical model sold or benchmarked in Korea
- `model_aliases.csv`
  - alias / spelling / survey-code normalization table
- `attribute_codebook.csv`
  - definitions for each dictionary field
- `trim_variant_map.csv`
  - optional trim-level extension table
- `schema.json`
  - machine-readable schema for integration
- `metadata.json`
  - package metadata

## Recommended workflow

1. Add or update a brand in `brand_master.csv`
2. Add or update a model in `model_master.csv`
3. Add aliases in `model_aliases.csv`
4. If needed, add trim rows in `trim_variant_map.csv`
5. Keep ids stable once used in downstream systems

## Core use cases

### Purchase prediction

Map intended or owned models into structured features such as:

- segment
- body type
- market position
- premium / luxury
- domestic / import
- price band and approximate KRW price range
- EV / HEV / PHEV / ICE
- ADAS and charging class
- family-use / executive-use / fleet-use tendency

### Automobile guide agent

Use the dictionary to answer:

- What segment is this model in Korea?
- Is it premium or mainstream?
- Domestic or imported?
- What powertrain class does it belong to?
- What are close competitor models?
- Is it family-oriented, executive-oriented, or premium lifestyle-oriented?

## Editing rules

- Leave ids unchanged after publication.
- Use lowercase snake case for ids.
- Use empty cells rather than ad hoc placeholders unless the codebook defines a placeholder.
- Add aliases generously; analysts usually under-document name variation.
- Interpret price ranges as market guidance, not transactional quotes.

## Suggested next step

Continue populating this dictionary from:

- survey coded model variables
- automaker Korea lineup pages
- registration and sales naming conventions
- internal CI coding conventions
