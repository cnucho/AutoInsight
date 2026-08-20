# Automobile Attribute Dictionary

This project includes an editable Korea-market package at:

- `assets/auto_market_knowledge/automobile_attribute_dictionary`

## What it is

An analyst-editable automobile ontology centered on the canonical `model` entity and scoped to the Korean market, not just Korean domestic production.

## What it supports

- purchase prediction feature engineering
- brand and model normalization from survey codes / free text
- automobile Q&A / recommendation agents
- competitor mapping and premium / segment classification
- Korea-market domestic vs import comparisons

## Why model-level is the right anchor

Brand-only dictionaries are too coarse for prediction.
Trim-only dictionaries are too granular for most survey workflows.
Model-level gives the best balance for:

- segment inference
- premium / mainstream inference
- domestic / import inference
- price-band inference
- body-type inference
- powertrain inference

## Korea-market scope

The dictionary is meant to capture:

- domestic brands sold in Korea
- imported brands actively marketed in Korea
- benchmark imports frequently compared in consideration sets
- premium and mainstream passenger models

## Suggested downstream use

1. Normalize survey values into `model_id`
2. Join `model_master`
3. Derive ML features such as:
   - intended_segment
   - intended_body_type
   - intended_market_position
   - intended_price_band
   - intended_premium_flag
   - intended_import_flag
   - intended_powertrain_class
   - intended_battery_range_class
4. Use `model_aliases` for Q&A parsing and retrieval
5. Use `trim_variant_map` for powertrain-specific recommendation logic

## Current structure improvements

- wider Korea-market domestic and import coverage
- richer attribute coverage for market position, pricing, ADAS, and EV charging
- source-of-truth package in `AutoInsight`
- CSV-compatible storage for analyst maintenance
- CSV-compatible storage for analyst maintenance
