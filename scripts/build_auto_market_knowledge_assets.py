from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = ROOT / "assets" / "auto_market_knowledge"
REUSABLE_DIR = ASSET_ROOT / "reusable_ci_concepts"
APP_DIR = ASSET_ROOT / "agency_autoguide"
EXT_DIR = ASSET_ROOT / "guide_semantic_extensions"


PACKAGE_SPECS = {
    "automobile_attribute_dictionary": {
        "layer": "object",
        "entities": {
            "brand_master": "brand_id",
            "model_master": "model_id",
            "model_aliases": "alias_id",
            "trim_variant_map": "trim_id",
        },
    },
    "consumer_market_actor_dictionary": {
        "layer": "actor",
        "entities": {
            "actor_attribute_master": "attribute_id",
            "actor_value_taxonomy": "value_id",
        },
    },
    "consumer_market_behavior_ontology": {
        "layer": "behavior",
        "entities": {
            "behavior_concept_master": "behavior_id",
            "behavior_phrase_map": "phrase_id",
        },
    },
}


TRANSLATOR_CONCEPTS = [
    {
        "concept_id": "purchase_intent",
        "label": "Purchase intent",
        "role": "outcome",
        "definition": "Stated desire or likelihood to buy a vehicle.",
        "agency_relevance": "Core conversion target for prospect sizing and campaign prioritization.",
        "autoguide_relevance": "Primary signal for how assertive the guide should be.",
    },
    {
        "concept_id": "purchase_plan",
        "label": "Purchase plan",
        "role": "outcome",
        "definition": "A planned purchase with at least partial timing or object specificity.",
        "agency_relevance": "Separates hot demand from broad aspiration.",
        "autoguide_relevance": "Determines whether to ask timing, budget, or shortlist questions first.",
    },
    {
        "concept_id": "actual_purchase",
        "label": "Actual purchase",
        "role": "outcome",
        "definition": "Observed completed vehicle purchase event.",
        "agency_relevance": "Ground-truth label for temporal conversion modeling.",
        "autoguide_relevance": "Used to avoid recommending already completed actions.",
    },
    {
        "concept_id": "say_do_gap",
        "label": "Say-do gap",
        "role": "method",
        "definition": "Difference between stated intent and subsequent purchase behavior.",
        "agency_relevance": "Explains why intent-only targeting needs calibration.",
        "autoguide_relevance": "Frames confidence and follow-up questions without overclaiming.",
    },
    {
        "concept_id": "brand_awareness",
        "label": "Brand awareness",
        "role": "outcome",
        "definition": "Whether a consumer knows a brand or model family.",
        "agency_relevance": "Top-funnel diagnosis and media planning.",
        "autoguide_relevance": "Controls whether the guide introduces or compares the brand.",
    },
    {
        "concept_id": "brand_consideration",
        "label": "Brand consideration",
        "role": "outcome",
        "definition": "Whether a brand or model is in the active consideration set.",
        "agency_relevance": "Mid-funnel conquest and defense targeting.",
        "autoguide_relevance": "Defines shortlist-aware comparison behavior.",
    },
    {
        "concept_id": "brand_usage",
        "label": "Brand usage",
        "role": "outcome",
        "definition": "Current or recent usage or ownership relationship with a brand.",
        "agency_relevance": "Retention, replacement, conquest, and loyalty segmentation.",
        "autoguide_relevance": "Anchors recommendations in current ownership context.",
    },
    {
        "concept_id": "brand_preference",
        "label": "Brand preference",
        "role": "outcome",
        "definition": "Relative liking or preference for a brand.",
        "agency_relevance": "Creative and offer strategy input.",
        "autoguide_relevance": "Protects user preference while showing credible alternatives.",
    },
    {
        "concept_id": "brand_loyalty",
        "label": "Brand loyalty",
        "role": "outcome",
        "definition": "Commitment or repeat tendency toward a brand.",
        "agency_relevance": "Retention and conquest difficulty signal.",
        "autoguide_relevance": "Controls how hard to push competitor options.",
    },
    {
        "concept_id": "brand_image",
        "label": "Brand image",
        "role": "driver",
        "definition": "Perceived associations around a brand or model.",
        "agency_relevance": "Message diagnosis and brand positioning.",
        "autoguide_relevance": "Explains recommendations using user-facing language.",
    },
    {
        "concept_id": "premium_image",
        "label": "Premium image",
        "role": "driver",
        "definition": "Perceived premium or luxury status.",
        "agency_relevance": "Premium conquest and upgrade potential.",
        "autoguide_relevance": "Supports premium alternative explanations.",
    },
    {
        "concept_id": "innovation_image",
        "label": "Innovation image",
        "role": "driver",
        "definition": "Perceived innovation, technology, or future orientation.",
        "agency_relevance": "EV, ADAS, and tech-forward messaging.",
        "autoguide_relevance": "Highlights tech-fit and novelty tradeoffs.",
    },
    {
        "concept_id": "practical_image",
        "label": "Practical image",
        "role": "driver",
        "definition": "Perceived usefulness, reliability, or everyday practicality.",
        "agency_relevance": "Family, fleet, and value positioning.",
        "autoguide_relevance": "Explains fit for routine usage contexts.",
    },
    {
        "concept_id": "product_quality",
        "label": "Product quality",
        "role": "driver",
        "definition": "Perceived or factual quality of a vehicle or brand.",
        "agency_relevance": "Trust and conversion driver analysis.",
        "autoguide_relevance": "Needs evidence-backed wording, not unsupported claims.",
    },
    {
        "concept_id": "safety_perception",
        "label": "Safety perception",
        "role": "driver",
        "definition": "Consumer perception of safety or risk.",
        "agency_relevance": "Family and premium positioning driver.",
        "autoguide_relevance": "Triggers safety-slot collection and cautious claims.",
    },
    {
        "concept_id": "price_sensitivity",
        "label": "Price sensitivity",
        "role": "driver",
        "definition": "How strongly price changes or budget constraints affect choice.",
        "agency_relevance": "Offer, incentive, and budget segment design.",
        "autoguide_relevance": "Determines budget-first recommendation paths.",
    },
    {
        "concept_id": "price_satisfaction",
        "label": "Price satisfaction",
        "role": "driver",
        "definition": "Evaluation of price fairness or acceptability.",
        "agency_relevance": "Value proposition diagnosis.",
        "autoguide_relevance": "Explains value tradeoffs and avoids quote-like pricing.",
    },
    {
        "concept_id": "price_barrier",
        "label": "Price barrier",
        "role": "barrier",
        "definition": "Price, financing, or affordability prevents consideration or purchase.",
        "agency_relevance": "Promotion and funnel-loss diagnosis.",
        "autoguide_relevance": "Moves conversation toward alternatives or budget constraints.",
    },
    {
        "concept_id": "value_for_money",
        "label": "Value for money",
        "role": "driver",
        "definition": "Perceived benefit relative to cost.",
        "agency_relevance": "Core value messaging and challenger-brand strategy.",
        "autoguide_relevance": "Supports balanced recommendation rationales.",
    },
    {
        "concept_id": "consumer_search_behavior",
        "label": "Consumer search behavior",
        "role": "driver",
        "definition": "How actively a consumer searches, compares, or validates options.",
        "agency_relevance": "Media and content journey targeting.",
        "autoguide_relevance": "Controls detail level and comparison depth.",
    },
    {
        "concept_id": "customer_experience",
        "label": "Customer experience",
        "role": "driver",
        "definition": "Purchase, service, or ownership experience.",
        "agency_relevance": "Retention and service-experience improvement.",
        "autoguide_relevance": "Captures pain points before recommending next steps.",
    },
    {
        "concept_id": "age_group",
        "label": "Age group",
        "role": "segment",
        "definition": "Age band used for segmentation.",
        "agency_relevance": "Profile feature and campaign audience control.",
        "autoguide_relevance": "Used only when user-supplied or analytically necessary.",
    },
    {
        "concept_id": "gender",
        "label": "Gender",
        "role": "segment",
        "definition": "Gender segment used for aggregate analysis.",
        "agency_relevance": "Optional profile dimension with fairness review.",
        "autoguide_relevance": "Avoid personalization unless explicitly relevant and allowed.",
    },
    {
        "concept_id": "region",
        "label": "Region",
        "role": "segment",
        "definition": "Geographic area or market region.",
        "agency_relevance": "Regional demand, dealer, and charging context.",
        "autoguide_relevance": "Supports local relevance without needing exact address.",
    },
    {
        "concept_id": "income_group",
        "label": "Income group",
        "role": "segment",
        "definition": "Household or personal income band.",
        "agency_relevance": "Affordability and premium propensity segmentation.",
        "autoguide_relevance": "Prefer explicit budget over inferred income.",
    },
    {
        "concept_id": "life_stage",
        "label": "Life stage",
        "role": "segment",
        "definition": "Household and family stage.",
        "agency_relevance": "Often stronger than age for vehicle needs.",
        "autoguide_relevance": "Drives family, commuter, and lifestyle fit questions.",
    },
    {
        "concept_id": "channel",
        "label": "Purchase channel",
        "role": "channel",
        "definition": "Preferred or observed purchase or information channel.",
        "agency_relevance": "Dealer, digital, CRM, and retail activation.",
        "autoguide_relevance": "Suggests next contact or research path.",
    },
    {
        "concept_id": "media_touchpoint",
        "label": "Media touchpoint",
        "role": "channel",
        "definition": "Advertising, content, or media source touching the consumer journey.",
        "agency_relevance": "Media mix and message testing.",
        "autoguide_relevance": "May explain where the user learned about options.",
    },
    {
        "concept_id": "market_benchmark",
        "label": "Market benchmark",
        "role": "method",
        "definition": "Reference market average or competitor baseline.",
        "agency_relevance": "Makes performance interpretable beyond raw percentages.",
        "autoguide_relevance": "Used to explain relative fit carefully.",
    },
    {
        "concept_id": "driver_model",
        "label": "Driver model",
        "role": "method",
        "definition": "Model estimating which features are associated with an outcome.",
        "agency_relevance": "Prioritizes levers and targetable signals.",
        "autoguide_relevance": "Internal explanation only; do not overstate causality.",
    },
    {
        "concept_id": "key_finding",
        "label": "Key finding",
        "role": "method",
        "definition": "Decision-relevant pattern or signal.",
        "agency_relevance": "Turns analysis into action points.",
        "autoguide_relevance": "Keeps answers concise and evidence-led.",
    },
    {
        "concept_id": "business_lever",
        "label": "Business lever",
        "role": "method",
        "definition": "Actionable marketing or product lever.",
        "agency_relevance": "Connects insight to campaign or product action.",
        "autoguide_relevance": "Maps user needs to next best action.",
    },
    {
        "concept_id": "recommendation_strength",
        "label": "Recommendation strength",
        "role": "method",
        "definition": "How strongly evidence supports an action.",
        "agency_relevance": "Controls test, monitor, or act decisions.",
        "autoguide_relevance": "Controls wording confidence.",
    },
]


GEUSANCA_CONCEPTS = [
    {
        "concept_id": "tri_state_desire",
        "label": "Desire state",
        "role": "state",
        "definition": "What a respondent intends, prefers, or places in a vehicle shortlist.",
        "source_evidence": "ci-auto-geusanca tri-state explorer",
        "agency_use": "Briefs demand-side target cells before purchase has happened.",
        "autoguide_use": "Starts with intent, shortlist, desired segment, import status, and luxury tier.",
    },
    {
        "concept_id": "tri_state_own_people",
        "label": "Own / people state",
        "role": "state",
        "definition": "Who the submarket is, including profile and ownership context available in safe data.",
        "source_evidence": "ci-auto-geusanca tri-state explorer",
        "agency_use": "Explains which people or submarkets generate a desire or outcome pattern.",
        "autoguide_use": "Collects profile and context slots only when useful and allowed.",
    },
    {
        "concept_id": "tri_state_purchased",
        "label": "Purchased state",
        "role": "state",
        "definition": "Observed linked next-year purchase and luxury conversion outcome.",
        "source_evidence": "ci-auto-geusanca tri-state explorer",
        "agency_use": "Connects intention and targeting to actual conversion outcomes.",
        "autoguide_use": "Keeps guidance calibrated against observed conversion, not intent alone.",
    },
    {
        "concept_id": "main_conversion_1y",
        "label": "One-year main purchase conversion",
        "role": "outcome",
        "definition": "Whether a respondent makes an observed vehicle purchase in the linked next year.",
        "source_evidence": "ci-auto-geusanca modeling assets",
        "agency_use": "Primary campaign prioritization and lead-temperature target.",
        "autoguide_use": "Internal confidence signal; do not expose as deterministic prediction.",
    },
    {
        "concept_id": "luxury_conversion_1y",
        "label": "One-year luxury conversion",
        "role": "outcome",
        "definition": "Whether a respondent converts into an observed luxury vehicle purchase in the linked next year.",
        "source_evidence": "ci-auto-geusanca modeling assets",
        "agency_use": "Premium-market targeting and upgrade sizing.",
        "autoguide_use": "Supports premium path suggestions only with explicit budget/preference evidence.",
    },
    {
        "concept_id": "brand_prediction_2026",
        "label": "2026 brand prediction",
        "role": "model",
        "definition": "Conditional brand prediction for likely 2026 purchasers using plan brands and profile context.",
        "source_evidence": "ci-auto-geusanca brand prediction summary",
        "agency_use": "Expected buyer allocation by brand and conquest/defense planning.",
        "autoguide_use": "Internal comparison signal; final advice should remain user-needs led.",
    },
    {
        "concept_id": "minimal_feature_strategy",
        "label": "Minimal feature strategy",
        "role": "method",
        "definition": "Use the smallest feature set within a small performance delta from the best model.",
        "source_evidence": "ci-auto-geusanca minimal_feature_recommendation",
        "agency_use": "Keeps deployment practical and explainable.",
        "autoguide_use": "Keeps slot collection short and respectful.",
    },
    {
        "concept_id": "construct_graph",
        "label": "Item-measurement-construct-frame graph",
        "role": "knowledge_model",
        "definition": "A many-to-many knowledge layer connecting survey items, measurements, constructs, and frames by year.",
        "source_evidence": "ci-auto-geusanca CEO longform construct strategy branch",
        "agency_use": "Turns long-running surveys into reusable market meaning assets.",
        "autoguide_use": "Supports stable concept scores even when exact survey questions change.",
    },
    {
        "concept_id": "intention_stability",
        "label": "Intention stability",
        "role": "driver",
        "definition": "Whether a respondent's purchase intention is stable, improving, declining, or volatile over time.",
        "source_evidence": "ci-auto-geusanca temporal feature importance",
        "agency_use": "Separates durable demand from momentary intent.",
        "autoguide_use": "Controls confidence and follow-up depth.",
    },
    {
        "concept_id": "response_recency",
        "label": "Response recency",
        "role": "driver",
        "definition": "How recently the respondent appeared in the longitudinal survey panel.",
        "source_evidence": "ci-auto-geusanca temporal feature importance",
        "agency_use": "Controls freshness of targeting signals.",
        "autoguide_use": "Avoids stale recommendations when context may have changed.",
    },
    {
        "concept_id": "parking_charging_feasibility",
        "label": "Parking and charging feasibility",
        "role": "driver",
        "definition": "Whether home, shared, or public parking context can practically support EV charging.",
        "source_evidence": "ci-auto-geusanca tri-state app housing field plus AutoInsight actor dictionary",
        "agency_use": "EV audience feasibility and infrastructure-sensitive targeting.",
        "autoguide_use": "Required slot before EV recommendations become confident.",
    },
]


CONCEPT_CROSSWALK = [
    ("purchase_intent", "behavior", "behavior_concept_master", "purchase_intent", "exact", "agency_autoguide", "Translator concept is the parent behavior concept."),
    ("purchase_plan", "behavior", "behavior_concept_master", "plans_to_purchase_within_1y", "close", "agency_autoguide", "Near-term plan is the operational purchase-plan target."),
    ("actual_purchase", "behavior", "behavior_concept_master", "purchase_event", "exact", "modeling", "Ground truth purchase event superclass."),
    ("brand_consideration", "behavior", "behavior_concept_master", "actively_considering", "close", "agency_autoguide", "Consideration concept maps to active shopping state."),
    ("brand_usage", "behavior", "behavior_concept_master", "owns_currently", "close", "agency_autoguide", "Usage/ownership relation for current vehicle context."),
    ("consumer_search_behavior", "behavior", "behavior_concept_master", "benchmarking", "close", "autoguide", "Search behavior often appears as active benchmarking."),
    ("age_group", "actor", "actor_attribute_master", "age_band", "exact", "modeling", "Auto package uses age_band as the local actor attribute."),
    ("gender", "actor", "actor_attribute_master", "gender", "exact", "modeling", "Aggregate profile dimension."),
    ("region", "actor", "actor_attribute_master", "region_macro", "close", "agency", "Macro region is the stable local level."),
    ("income_group", "actor", "actor_attribute_master", "household_income_band", "close", "agency", "Auto package uses household income band."),
    ("life_stage", "actor", "actor_attribute_master", "life_stage", "exact", "agency_autoguide", "Core needs segment."),
    ("price_sensitivity", "actor", "actor_attribute_master", "price_sensitivity", "exact", "agency_autoguide", "Actor-side price response attribute."),
    ("customer_experience", "actor", "actor_attribute_master", "main_usage_context", "related", "autoguide", "Usage context captures much of the experience frame."),
    ("channel", "actor", "actor_attribute_master", "digital_research_intensity", "related", "agency", "Channel behavior begins with digital research intensity in this package."),
    ("brand_awareness", "object", "brand_master", "brand_id", "schema", "agency", "Brand-level object identity supports awareness metrics."),
    ("brand_preference", "object", "brand_master", "brand_id", "schema", "agency", "Preference is measured toward brand objects."),
    ("brand_loyalty", "object", "brand_master", "brand_id", "schema", "agency", "Loyalty is measured toward brand objects."),
    ("brand_image", "object", "brand_master", "brand_id", "schema", "agency", "Image is measured toward brand or model objects."),
    ("premium_image", "object", "model_master", "premium_flag", "attribute", "agency_autoguide", "Model and brand premium flags support premium-image logic."),
    ("innovation_image", "object", "model_master", "adas_level", "related", "agency_autoguide", "Tech signals include ADAS, EV, and charging fields."),
    ("practical_image", "object", "model_master", "family_use_flag", "related", "agency_autoguide", "Family/fleet/commercial flags support practicality logic."),
    ("product_quality", "object", "model_master", "model_id", "schema", "autoguide", "Quality claims require external evidence; dictionary only identifies object."),
    ("safety_perception", "object", "model_master", "adas_level", "related", "autoguide", "ADAS is a proxy slot, not a safety proof."),
    ("price_satisfaction", "object", "model_master", "price_band", "related", "agency_autoguide", "Price band supports value and fairness discussions."),
    ("price_barrier", "object", "model_master", "price_band", "related", "agency_autoguide", "Price barrier can trigger downshift/used/lease alternatives."),
    ("value_for_money", "object", "model_master", "market_position", "related", "agency_autoguide", "Market position and price band support value framing."),
    ("market_benchmark", "object", "model_master", "competitor_models", "related", "agency_autoguide", "Competitor_models encodes benchmark set candidates."),
    ("driver_model", "translator_only", "", "", "concept", "modeling", "Method concept used by modeling scripts."),
    ("say_do_gap", "translator_only", "", "", "concept", "modeling", "Derived from current intent and future actual purchase."),
    ("key_finding", "translator_only", "", "", "concept", "agency", "Reporting concept."),
    ("business_lever", "translator_only", "", "", "concept", "agency", "Activation concept."),
    ("recommendation_strength", "translator_only", "", "", "concept", "agency_autoguide", "Output-control concept."),
    ("tri_state_desire", "behavior", "behavior_concept_master", "purchase_intent", "related", "agency_autoguide", "Tri-state desire starts from purchase intent and planned object fields."),
    ("tri_state_own_people", "actor", "actor_attribute_master", "ownership_stage", "related", "agency_autoguide", "Own/people state uses profile, ownership, and household context."),
    ("tri_state_purchased", "behavior", "behavior_concept_master", "purchase_event", "related", "agency_autoguide", "Purchased state maps to linked observed purchase event."),
    ("main_conversion_1y", "behavior", "behavior_concept_master", "purchased_this_year", "related", "modeling", "One-year linked purchase target is the deployment label."),
    ("luxury_conversion_1y", "object", "model_master", "luxury_flag", "attribute", "modeling", "Luxury conversion depends on observed purchase plus luxury/public label."),
    ("brand_prediction_2026", "object", "brand_master", "brand_id", "schema", "modeling", "Brand prediction classes are canonical brand objects plus OTHER."),
    ("minimal_feature_strategy", "translator_only", "", "", "concept", "agency_autoguide", "Slot economy and explainable deployment principle."),
    ("construct_graph", "translator_only", "", "", "concept", "agency_autoguide", "Longform survey asset knowledge model."),
    ("intention_stability", "behavior", "behavior_concept_master", "purchase_intent", "related", "modeling", "Temporal feature derived from repeated purchase-intention measurements."),
    ("response_recency", "actor", "actor_attribute_master", "purchase_role", "related", "modeling", "Panel freshness is a respondent-context signal, not a market attribute."),
]


TARGETING_SEGMENTS = [
    {
        "segment_id": "hot_near_term_family_suv",
        "label": "Near-term family SUV intenders",
        "actor_rules": "life_stage=family_with_young_children|children_presence in preschool_child,school_age_child",
        "behavior_rules": "plans_to_purchase_within_1y|actively_considering",
        "object_rules": "body_type=suv|family_use_flag=1|price_band in mainstream_family,upper_mainstream_family",
        "agency_use": "Family SUV campaign audience and message test cell.",
        "autoguide_use": "Ask seating, cargo, safety, parking, and budget slots before recommending.",
        "priority": "high",
        "cautions": "Do not infer child status unless supplied by survey or user.",
    },
    {
        "segment_id": "premium_import_upgrade_prospect",
        "label": "Premium import upgrade prospect",
        "actor_rules": "household_income_band in upper_80_120m,high_120m_plus|brand_openness=open_to_many",
        "behavior_rules": "plans_to_purchase_within_1y|benchmarking",
        "object_rules": "premium_flag=1|domestic_import_flag=import",
        "agency_use": "Premium conquest, upgrade, and competitor-set diagnosis.",
        "autoguide_use": "Compare ownership cost, service network, image, and alternative premium models.",
        "priority": "high",
        "cautions": "Use budget and preference evidence before premium recommendation.",
    },
    {
        "segment_id": "ev_ready_commuter",
        "label": "EV-ready commuter",
        "actor_rules": "powertrain_readiness=ev_ready|parking_charging_feasibility=home_charging_ready|main_usage_context=commuting",
        "behavior_rules": "actively_considering|plans_to_purchase_within_1y",
        "object_rules": "ev_flag=1|battery_range_class in mid_350_450,mid_450_550,long_550_plus",
        "agency_use": "EV adoption audience, charging-message, and model-fit segmentation.",
        "autoguide_use": "Ask charging access, commute distance, fast-charge expectations, and winter range tolerance.",
        "priority": "high",
        "cautions": "Charging access is a feasibility constraint, not a lifestyle stereotype.",
    },
    {
        "segment_id": "value_constrained_mainstream_intender",
        "label": "Value-constrained mainstream intender",
        "actor_rules": "price_sensitivity=high|household_income_band in mid_40_60m,upper_60_80m",
        "behavior_rules": "wants_to_purchase|plans_to_purchase_within_1y",
        "object_rules": "market_position=mainstream|price_band in entry_value,mainstream_compact",
        "agency_use": "Incentive, financing, entry trim, and value-message planning.",
        "autoguide_use": "Surface total-cost and practical alternatives before premium options.",
        "priority": "medium",
        "cautions": "Do not use inferred income in user-facing conversation.",
    },
    {
        "segment_id": "replacement_owner_defense",
        "label": "Current-owner replacement defense",
        "actor_rules": "ownership_stage=replacement_owner|brand_openness in loyal,consider_select_brands",
        "behavior_rules": "owns_since_before_current_year|plans_to_purchase_within_1y",
        "object_rules": "current_brand_id known|competitor_models not empty",
        "agency_use": "Retention and replacement-cycle defense.",
        "autoguide_use": "Start from current vehicle pain points and replacement goals.",
        "priority": "medium",
        "cautions": "Separate ownership satisfaction from brand loyalty.",
    },
    {
        "segment_id": "digital_benchmark_shopper",
        "label": "Digital benchmark shopper",
        "actor_rules": "digital_research_intensity=heavy|brand_openness=open_to_many",
        "behavior_rules": "benchmarking|actively_considering",
        "object_rules": "competitor_models not empty",
        "agency_use": "Comparison content, retargeting, and explainer creative.",
        "autoguide_use": "Offer transparent tradeoff tables and shortlist narrowing.",
        "priority": "medium",
        "cautions": "Avoid overwhelming the user; ask which tradeoff matters most.",
    },
]


FEATURE_BLUEPRINTS = [
    ("intent_near_term_flag", "behavior", "Q1901", "plans_to_purchase_within_1y", "purchase_conversion_model", "lead_temperature", "Map intent codes 1/2 to 1 and code 3 to 0 when definitions match.", "Verify survey-year wording before reuse."),
    ("actual_purchase_next1_flag", "behavior", "B_next1", "purchased_next_year", "purchase_conversion_label", "ground_truth", "Link respondent-year to next-year purchase indicator.", "Requires stable respondent id and year."),
    ("actual_brand_next1", "object", "brand_next1", "brand_id", "brand_prediction_label", "brand_outcome", "Map observed next-year brand code to canonical brand_id where label map exists.", "Keep unmapped codes as OTHER until resolved."),
    ("planned_brand_1", "object", "Q190201", "brand_id", "brand_prediction_feature", "shortlist_context", "Map first planned brand to canonical brand_id.", "Preserve raw code and label."),
    ("planned_brand_2", "object", "Q191101", "brand_id", "brand_prediction_feature", "shortlist_context", "Map second planned brand to canonical brand_id.", "Preserve raw code and label."),
    ("planned_vehicle_class", "object", "Q190202", "segment", "purchase_conversion_feature", "needs_probe", "Map intended vehicle class to model segment/body_type where possible.", "Do not force model-level match from broad class."),
    ("intended_luxury_flag", "object", "Q190210|Q191110", "luxury_flag", "premium_conversion_feature", "premium_interest", "Flag luxury/public intent from primary and secondary plan fields.", "Check year-specific labels."),
    ("current_brand", "object", "Q01010101", "brand_id", "retention_feature", "current_ownership_context", "Map current owned brand code to canonical brand_id.", "May be missing for non-owners."),
    ("current_import_flag", "object", "Q01010108", "domestic_import_flag", "premium_conversion_feature", "ownership_context", "Map current vehicle domestic/import status.", "Validate code direction by year."),
    ("current_luxury_flag", "object", "Q01010110", "luxury_flag", "premium_conversion_feature", "ownership_context", "Map current vehicle public/luxury status.", "Validate code direction by year."),
    ("age_band", "actor", "DEMO02", "age_band", "segmentation_feature", "profile_slot", "Map demo age code to actor age_band taxonomy.", "Use aggregate/reporting safeguards."),
    ("gender", "actor", "DEMO01", "gender", "segmentation_feature", "profile_slot", "Map demo gender code to actor gender taxonomy.", "Use only where analysis policy allows."),
    ("household_income_band", "actor", "DEMO08|DQ08", "household_income_band", "affordability_feature", "budget_proxy_internal", "Map income variables to household_income_band.", "Prefer explicit budget in autoguide UI."),
    ("region_macro", "actor", "DEMO04", "region_macro", "regional_feature", "local_context", "Map geography code to macro region.", "Do not expose exact location unless supplied."),
    ("parking_charging_feasibility", "actor", "derived_or_future_survey", "parking_charging_feasibility", "ev_propensity_feature", "ev_feasibility_slot", "Derive from housing and charging access questions when available.", "Mark unknown when not measured."),
    ("digital_research_intensity", "actor", "derived_or_future_survey", "digital_research_intensity", "media_feature", "detail_level", "Derive from information-channel and comparison-search items.", "Do not infer from browsing behavior without consent."),
]


DIALOGUE_FRAMES = [
    ("buying_intent_triage", "purchase_intent|purchase_plan", "time_window|budget_band|body_type|current_vehicle", "Classify lead temperature and ask the minimum next slot.", "Do not say the user will definitely buy.", "Ask one missing slot or show likely fit classes."),
    ("ev_fit_check", "powertrain_readiness|innovation_image", "charging_access|daily_distance|budget_band|range_expectation", "Determine whether EV should stay in shortlist.", "Do not claim real-world range without source.", "Compare EV, HEV, and ICE tradeoffs."),
    ("family_vehicle_shortlist", "life_stage|safety_perception|practical_image", "seat_count|cargo_need|parking_context|budget_band", "Build family-fit shortlist logic.", "Do not assume family composition from age.", "Recommend segment/body-type candidates."),
    ("premium_upgrade_compare", "premium_image|brand_preference|price_sensitivity", "current_vehicle|premium_reason|budget_band|service_priority", "Compare premium upgrade paths and risks.", "Do not use prestige pressure.", "Show premium vs upper-mainstream alternatives."),
    ("brand_conquest_defense", "brand_usage|brand_loyalty|brand_consideration", "current_brand|shortlist_brands|switch_reason|pain_point", "Decide whether to defend current brand or suggest competitors.", "Do not disparage competitors without evidence.", "Ask switch reason or compare top two brands."),
    ("value_barrier_resolution", "price_barrier|value_for_money", "budget_band|must_have_features|tradeoff_tolerance", "Resolve affordability barrier with practical alternatives.", "Do not imply financing eligibility.", "Suggest downshift, trim, HEV/ICE, or used alternatives."),
    ("benchmark_shopper_compare", "consumer_search_behavior|market_benchmark", "shortlist_models|decision_criteria|must_not_have", "Provide structured comparison for active shoppers.", "Do not overload with every field.", "Rank by chosen criteria and flag missing evidence."),
    ("agency_campaign_brief", "key_finding|business_lever|recommendation_strength", "target_segment|evidence_metric|activation_channel|risk_note", "Convert analysis signal into agency action brief.", "Do not turn correlation into causality.", "Produce test/act/monitor recommendation."),
    ("tri_state_explorer_query", "tri_state_desire|tri_state_own_people|tri_state_purchased", "known_state|unknown_state|filter_context|minimum_base", "Infer one state from one or two supplied states using matched records.", "Do not imply individual-level certainty.", "Show matched filters, base size, conversion rates, and top distributions."),
    ("minimal_slot_modeling", "minimal_feature_strategy|main_conversion_1y|luxury_conversion_1y", "task|required_features|optional_features|performance_delta", "Keep predictive workflows explainable and light enough for app use.", "Do not ask for extra slots that do not improve actionability.", "Use recommended minimal features first; escalate only when needed."),
]


QUESTIONNAIRE_MAP = [
    ("Q1901", "purchase_intent", "behavior", "purchase_intention_code", "Current-wave automobile purchase intention code.", "existing_script_reference"),
    ("Q190201", "brand_consideration", "object", "planned_brand_1", "First planned or intended purchase brand.", "existing_script_reference"),
    ("Q191101", "brand_consideration", "object", "planned_brand_2", "Second planned or intended purchase brand.", "existing_script_reference"),
    ("Q190202", "purchase_plan", "object", "planned_vehicle_class_1", "Primary planned vehicle class or type.", "existing_script_reference"),
    ("Q191102", "purchase_plan", "object", "planned_vehicle_class_2", "Secondary planned vehicle class or type.", "existing_script_reference"),
    ("Q190208", "purchase_plan", "object", "planned_import_flag_1", "Primary planned domestic/import status.", "existing_script_reference"),
    ("Q191108", "purchase_plan", "object", "planned_import_flag_2", "Secondary planned domestic/import status.", "existing_script_reference"),
    ("Q190210", "premium_image", "object", "planned_luxury_flag_1", "Primary planned public/luxury status.", "existing_script_reference"),
    ("Q191110", "premium_image", "object", "planned_luxury_flag_2", "Secondary planned public/luxury status.", "existing_script_reference"),
    ("B_next1", "actual_purchase", "behavior", "actual_purchase_next_year", "Linked next-year observed purchase indicator.", "derived_panel"),
    ("brand_next1", "actual_purchase", "object", "actual_brand_next_year", "Linked next-year observed purchase brand.", "derived_panel"),
    ("Q01010101", "brand_usage", "object", "current_brand", "Current owned vehicle brand code.", "existing_script_reference"),
    ("Q01010108", "brand_usage", "object", "current_import_flag", "Current vehicle domestic/import status.", "existing_script_reference"),
    ("Q01010110", "premium_image", "object", "current_luxury_flag", "Current vehicle public/luxury status.", "existing_script_reference"),
    ("DEMO01", "gender", "actor", "gender", "Respondent gender code.", "existing_script_reference"),
    ("DEMO02", "age_group", "actor", "age_band", "Respondent age band code.", "existing_script_reference"),
    ("DEMO04", "region", "actor", "region_macro", "Respondent macro-region or area code.", "existing_script_reference"),
    ("DEMO08", "income_group", "actor", "household_income_band", "Household income code.", "existing_script_reference"),
    ("DQ08", "income_group", "actor", "income_detail", "Detailed income or affordability-adjacent code.", "existing_script_reference"),
    ("survey_year_count", "response_recency", "actor", "survey_year_count", "Number of observed survey years in the public-use linked dataset.", "public_use_app_field"),
    ("main_conversion_1y", "main_conversion_1y", "behavior", "linked_purchase_conversion", "Public-use linked next-year main purchase conversion.", "public_use_app_field"),
    ("luxury_conversion_1y", "luxury_conversion_1y", "object", "linked_luxury_conversion", "Public-use linked next-year luxury conversion when observed.", "public_use_app_field"),
]


TRI_STATE_MODEL = [
    {
        "state_id": "desire",
        "label": "Desire",
        "source_fields": "purchase_intention_code|top_choice_segment_code|top_choice_body_type_code|top_choice_import_status_code|top_choice_import_tier_code|second_choice_segment_code|second_choice_import_tier_code",
        "canonical_layers": "behavior|object",
        "meaning": "Intention, shortlist, desired segment, domestic/import status, and public/luxury tier.",
        "agency_use": "Size and describe demand before purchase.",
        "autoguide_use": "Ask what the user wants and what tradeoff matters.",
        "cautions": "Desire is not purchase; always keep say-do gap framing.",
    },
    {
        "state_id": "own_people",
        "label": "Own / people",
        "source_fields": "age_group_code|region_code|family_stage_code|housing_type_code|household_income_code_dq|personal_income_code|survey_year_count",
        "canonical_layers": "actor",
        "meaning": "Respondent or submarket profile, household context, and panel history.",
        "agency_use": "Identify who over-indexes for a desire or outcome.",
        "autoguide_use": "Collect only the profile slots needed for fit.",
        "cautions": "Public-use app does not expose exact owned model names.",
    },
    {
        "state_id": "purchased",
        "label": "Purchased",
        "source_fields": "main_conversion_1y|luxury_conversion_1y|luxury_conversion_observed_1y",
        "canonical_layers": "behavior|object",
        "meaning": "Linked next-year observed purchase and luxury conversion outcome.",
        "agency_use": "Validate which desires and people actually convert.",
        "autoguide_use": "Use aggregate outcomes to calibrate confidence.",
        "cautions": "Outcome is linked and historical; do not present as an individual guarantee.",
    },
]


PUBLIC_APP_FIELD_MAP = [
    ("year", "year", "survey_year", "time", "context", "Survey year.", "Tri-state filter and cohort comparison."),
    ("intent", "purchase_intention_code", "purchase_intent", "behavior", "desire", "New/used purchase intention.", "Lead-temperature and conversion modeling."),
    ("segment", "top_choice_segment_code", "purchase_plan", "object", "desire", "Desired first-choice vehicle segment.", "Shortlist and needs inference."),
    ("body", "top_choice_body_type_code", "practical_image", "object", "desire", "Desired body type.", "Lifestyle and usage fit."),
    ("import_status", "top_choice_import_status_code", "brand_preference", "object", "desire", "Domestic/import status preference.", "Domestic/import conquest or defense."),
    ("tier", "top_choice_import_tier_code", "premium_image", "object", "desire", "Public/luxury tier preference.", "Premium path detection."),
    ("second_segment", "second_choice_segment_code", "purchase_plan", "object", "desire", "Second-choice segment.", "Tradeoff and fallback logic."),
    ("second_tier", "second_choice_import_tier_code", "premium_image", "object", "desire", "Second-choice public/luxury tier.", "Premium openness signal."),
    ("family", "family_stage_code", "life_stage", "actor", "own_people", "Family or household stage.", "Family-fit targeting."),
    ("housing", "housing_type_code", "parking_charging_feasibility", "actor", "own_people", "Housing type.", "EV and parking feasibility proxy."),
    ("household_income", "household_income_code_dq", "income_group", "actor", "own_people", "Household income band.", "Internal affordability proxy."),
    ("personal_income", "personal_income_code", "income_group", "actor", "own_people", "Personal income band.", "Internal affordability proxy."),
    ("age", "age_group_code", "age_group", "actor", "own_people", "Age group.", "Aggregate profile segment."),
    ("region", "region_code", "region", "actor", "own_people", "Region.", "Local market context."),
    ("survey_year_count", "survey_year_count", "response_recency", "actor", "own_people", "Observed survey-year count.", "Panel history and signal stability."),
    ("purchased", "main_conversion_1y", "main_conversion_1y", "behavior", "purchased", "Linked next-year purchase target.", "Ground-truth conversion outcome."),
    ("luxury_purchased", "luxury_conversion_1y", "luxury_conversion_1y", "object", "purchased", "Linked luxury conversion target.", "Premium outcome."),
    ("luxury_observed", "luxury_conversion_observed_1y", "luxury_conversion_1y", "object", "purchased", "Whether luxury conversion label is observed.", "Missingness guardrail."),
]


MODEL_STRATEGY_BLUEPRINTS = [
    {
        "strategy_id": "main_conversion_1y_minimal",
        "task": "main_conversion_1y",
        "target_definition": "Predict whether a 2025 respondent will make an actual vehicle purchase in 2026.",
        "base_population": "2025 respondents with valid Q1901 in {1,2,3}",
        "recommended_features": "Q1901|Q190204|Q190202|Q190210|DEMO02|DEMO09|DEMO08|DQ08|DQ05|DQ0801|Q191102|DQ04",
        "metric_summary": "CatBoost tuned + Platt calibrated; selected k=12 within PR-AUC delta <= 0.003.",
        "deployment_note": "Train 2019-2023, calibrate 2024, score 2025 for 2026.",
        "agency_use": "Rank lead-temperature and audience coverage.",
        "autoguide_use": "Ask only high-value slots first.",
        "cautions": "Use probability bands, not deterministic claims.",
    },
    {
        "strategy_id": "luxury_conversion_1y_minimal",
        "task": "luxury_conversion_1y",
        "target_definition": "Predict observed luxury purchase conversion in the linked next year.",
        "base_population": "Q1901 in {1,2} and valid next-year luxury/public label",
        "recommended_features": "Q1901|Q190210|Q191110|Q190208|DQ0801|DQ05",
        "metric_summary": "Minimal k=6 feature set; best-signal fields are luxury/import intent, income, and housing.",
        "deployment_note": "Use as premium path indicator, not an affordability decision.",
        "agency_use": "Premium-market audience scoring and message testing.",
        "autoguide_use": "Trigger premium comparison only when user need/budget supports it.",
        "cautions": "Avoid inferred-status pressure.",
    },
    {
        "strategy_id": "brand_prediction_2026_hybrid",
        "task": "brand_prediction_2026",
        "target_definition": "Predict likely purchase brand conditional on making a purchase.",
        "base_population": "Scoreable 2025 respondents with plan-brand fields.",
        "recommended_features": "Q1901|Q190201|Q191101|Q190202|Q191102|Q190204|Q191104|Q190208|Q191108|Q190210|Q191110|Q01010101|Q01010102|Q01010108|Q01010110|DEMO01|DEMO02|DEMO04|DEMO07|DEMO08|DEMO09|DQ02|DQ04|DQ05|DQ06|DQ07|DQ08|DQ0801",
        "metric_summary": "Hybrid rule keeps plan1 brand unless switch model probability >= 0.9.",
        "deployment_note": "Top classes: Hyundai, Kia, Genesis, Renault Korea, BMW, KGM, Chevrolet, Mercedes-Benz, OTHER.",
        "agency_use": "Conquest/defense and expected buyer allocation by brand.",
        "autoguide_use": "Use as comparison prior, not as final recommendation.",
        "cautions": "Plan1 baseline is strong; model override should be conservative.",
    },
]


TEMPORAL_CONSTRUCTS = [
    {
        "construct_id": "premium_orientation",
        "frame_id": "premium_market_frame",
        "definition": "Preference or movement toward premium/luxury vehicle choices.",
        "example_measurements": "Q190210|Q191110|current_luxury_flag|premium model shortlist",
        "time_variance_rule": "Membership strength may change as luxury labels and market tiers evolve.",
        "scoring_use": "Premium audience sizing, upgrade paths, and luxury conversion modeling.",
        "review_rule": "Human review when market tier definitions change.",
    },
    {
        "construct_id": "ev_readiness",
        "frame_id": "powertrain_transition_frame",
        "definition": "Ability and openness to move toward EV or electrified vehicles.",
        "example_measurements": "powertrain_readiness|housing_type|parking_charging_feasibility|EV model consideration",
        "time_variance_rule": "Older years may use proxy measures; newer years should prefer direct charging/readiness items.",
        "scoring_use": "EV audience strategy and guide slot collection.",
        "review_rule": "Do not infer EV readiness from income or age alone.",
    },
    {
        "construct_id": "safety_expectation",
        "frame_id": "family_practicality_frame",
        "definition": "Expectation that safety-related features or perceptions matter in vehicle choice.",
        "example_measurements": "safety_perception|ADAS awareness|family_stage|children_presence",
        "time_variance_rule": "Feature meanings can shift from premium differentiator to market baseline.",
        "scoring_use": "Family vehicle messaging and autoguide safety slot prompts.",
        "review_rule": "Safety claims need external evidence beyond survey constructs.",
    },
    {
        "construct_id": "intention_stability",
        "frame_id": "longitudinal_signal_frame",
        "definition": "Consistency or trend of purchase intention across respondent years.",
        "example_measurements": "average_intention_score_cat|intention_variability_cat|trend_in_intention_scores_over_time_cat",
        "time_variance_rule": "Requires repeated respondent-year linkage.",
        "scoring_use": "Durable lead scoring and confidence calibration.",
        "review_rule": "Mark as unavailable for one-shot surveys.",
    },
    {
        "construct_id": "value_constraint",
        "frame_id": "affordability_frame",
        "definition": "Budget, price, or value sensitivity that constrains purchase path.",
        "example_measurements": "price_sensitivity|household_income_band|personal_income_code|price_band",
        "time_variance_rule": "Income and price bands need inflation/market-period normalization.",
        "scoring_use": "Offer design and value-path autoguide logic.",
        "review_rule": "Prefer explicit budget over inferred income in user-facing flows.",
    },
]


ITEM_CONSTRUCT_MEMBERSHIP = [
    ("Q1901", "Purchase intention", "longitudinal_signal_frame", "intention_stability", "core_measure", "high", "all_years_when_wording_stable", "Base desire measure and temporal trend input."),
    ("Q190210", "Planned public/luxury tier", "premium_market_frame", "premium_orientation", "core_measure", "high", "year_specific_label_check", "Primary premium/luxury intent signal."),
    ("Q191110", "Second-choice public/luxury tier", "premium_market_frame", "premium_orientation", "supporting_measure", "medium", "year_specific_label_check", "Captures premium openness beyond first choice."),
    ("Q190208", "Planned domestic/import status", "premium_market_frame", "premium_orientation", "supporting_measure", "medium", "year_specific_label_check", "Import intent can support premium frame but is not equivalent to luxury."),
    ("Q190202", "Planned vehicle class", "family_practicality_frame", "safety_expectation", "proxy_measure", "low", "segment_definition_check", "SUV/MPV preference can proxy family practicality, not direct safety."),
    ("Q190204", "Planned body type", "family_practicality_frame", "safety_expectation", "proxy_measure", "low", "body_type_definition_check", "Body type contributes to practicality frame."),
    ("DQ05", "Housing type", "powertrain_transition_frame", "ev_readiness", "proxy_measure", "medium", "all_years_when_available", "Housing helps infer charging feasibility, with caution."),
    ("DQ0801", "Personal income", "affordability_frame", "value_constraint", "proxy_measure", "medium", "inflation_sensitive", "Use internally; prefer explicit budget in guide flows."),
    ("DEMO09", "Region", "powertrain_transition_frame", "ev_readiness", "context_measure", "low", "region_code_check", "Region can shape EV infrastructure context."),
    ("average_intention_score_cat", "Average intention score", "longitudinal_signal_frame", "intention_stability", "derived_score", "high", "requires_panel_history", "Derived temporal construct score."),
    ("intention_variability_cat", "Intention variability", "longitudinal_signal_frame", "intention_stability", "derived_score", "high", "requires_panel_history", "Separates stable demand from volatile intent."),
]


ACTOR_ATTRIBUTE_EXTENSIONS = [
    ("budget_band", "Budget Band", "Budget Band", "financial", "categorical", "attribute", "1", "1", "Declared or inferred vehicle purchase budget band.", "budget_under_30m|budget_30_50m|budget_50_80m|budget_80_120m|budget_120m_plus", "Prefer explicit budget for guide use."),
    ("financing_preference", "Financing Preference", "Financing Preference", "financial", "categorical", "attribute", "1", "1", "Preferred payment or financing mode.", "cash|loan|lease|installment|undecided", "Useful for offer and affordability paths."),
    ("monthly_payment_tolerance", "Monthly Payment Tolerance", "Monthly Payment Tolerance", "financial", "categorical", "attribute", "1", "1", "Comfortable monthly payment range for financed or leased purchase.", "low_payment|mid_payment|high_payment|unknown", "Use only when user provides it."),
    ("total_cost_sensitivity", "Total Cost Sensitivity", "Total Cost Sensitivity", "financial", "categorical", "attribute", "1", "1", "Sensitivity to fuel electricity insurance maintenance tax and depreciation.", "total_cost_high|total_cost_medium|total_cost_low", "Important for EV HEV ICE tradeoff logic."),
    ("replacement_cycle_stage", "Replacement Cycle Stage", "Replacement Cycle Stage", "mobility", "categorical", "attribute", "1", "1", "Where the consumer is in a replacement or upgrade cycle.", "early_research|active_replacement|urgent_replacement|postponed_replacement", "Key lead timing signal."),
    ("current_vehicle_satisfaction", "Current Vehicle Satisfaction", "Current Vehicle Satisfaction", "mobility", "categorical", "attribute", "1", "1", "Satisfaction or pain level with the current vehicle.", "satisfied|neutral|dissatisfied|pain_point_specific", "Useful for conquest and retention logic."),
    ("trade_in_readiness", "Trade In Readiness", "Trade In Readiness", "mobility", "categorical", "attribute", "1", "1", "Readiness to trade in or sell the current vehicle.", "trade_in_ready|needs_valuation|not_ready|no_vehicle", "Bridge from current ownership to purchase action."),
    ("decision_urgency", "Decision Urgency", "Decision Urgency", "decision", "categorical", "attribute", "1", "1", "How urgently a purchase decision must be made.", "urgent_0_3m|soon_3_6m|this_year|later|unknown", "Separates guide pace and campaign priority."),
    ("decision_confidence", "Decision Confidence", "Decision Confidence", "decision", "categorical", "attribute", "1", "1", "How confident the consumer is about their current shortlist.", "decided|leaning|open|confused", "Controls recommendation depth."),
    ("family_decision_style", "Family Decision Style", "Family Decision Style", "decision", "categorical", "attribute", "1", "1", "How household members participate in purchase choice.", "solo|couple_joint|family_consensus|company_or_fleet", "Useful for message and guide framing."),
    ("purchase_channel_preference", "Purchase Channel Preference", "Purchase Channel Preference", "channel", "categorical", "attribute", "1", "1", "Preferred route for research contact or purchase.", "dealer_visit|online_quote|phone_consult|app_self_service|undecided", "Connects guide to next best action."),
    ("dealer_service_priority", "Dealer Service Priority", "Dealer Service Priority", "channel", "categorical", "attribute", "1", "1", "Importance of nearby dealer service or maintenance network.", "service_high|service_medium|service_low", "Important for import and premium comparison."),
    ("safety_priority", "Safety Priority", "Safety Priority", "needs", "categorical", "attribute", "1", "1", "How strongly safety features and perceived safety shape choice.", "safety_high|safety_medium|safety_low", "Requires evidence backed claims."),
    ("cargo_space_need", "Cargo Space Need", "Cargo Space Need", "needs", "categorical", "attribute", "1", "1", "Need for luggage cargo stroller pet or leisure storage.", "cargo_high|cargo_medium|cargo_low", "Useful for SUV MPV wagon hatchback comparison."),
    ("seating_need", "Seating Need", "Seating Need", "needs", "categorical", "attribute", "1", "1", "Expected seating capacity or passenger load.", "seat_2_4|seat_5|seat_6_7|seat_8_plus", "Core family and MPV slot."),
    ("technology_priority", "Technology Priority", "Technology Priority", "needs", "categorical", "attribute", "1", "1", "Importance of infotainment software ADAS and connected features.", "tech_high|tech_medium|tech_low", "Supports innovation and EV readiness frames."),
    ("comfort_priority", "Comfort Priority", "Comfort Priority", "needs", "categorical", "attribute", "1", "1", "Importance of ride comfort quietness and interior comfort.", "comfort_high|comfort_medium|comfort_low", "Useful for sedan SUV premium comparison."),
    ("brand_origin_preference", "Brand Origin Preference", "Brand Origin Preference", "attitudinal", "categorical", "attribute", "1", "1", "Preference for domestic imported or no-origin-bias choices.", "domestic_pref|import_pref|origin_neutral", "Connects to domestic import object fields."),
    ("environmental_orientation", "Environmental Orientation", "Environmental Orientation", "attitudinal", "categorical", "attribute", "1", "1", "Importance of low-emission or environmental considerations.", "eco_high|eco_medium|eco_low", "Supports EV HEV recommendation logic."),
    ("resale_value_sensitivity", "Resale Value Sensitivity", "Resale Value Sensitivity", "financial", "categorical", "attribute", "1", "1", "Sensitivity to expected resale value and depreciation.", "resale_high|resale_medium|resale_low", "Useful for brand and segment comparison."),
    ("maintenance_cost_sensitivity", "Maintenance Cost Sensitivity", "Maintenance Cost Sensitivity", "financial", "categorical", "attribute", "1", "1", "Sensitivity to maintenance repair and ownership cost.", "maintenance_high|maintenance_medium|maintenance_low", "Useful for import and powertrain advice."),
]


ACTOR_VALUE_EXTENSIONS = [
    ("budget_under_30m", "budget_band", "", "Under 30M KRW", "Under 30M KRW", "ordered_band", "1", "1", "Entry budget band."),
    ("budget_30_50m", "budget_band", "", "30M-50M KRW", "30M-50M KRW", "ordered_band", "2", "1", "Mainstream compact to family band."),
    ("budget_50_80m", "budget_band", "", "50M-80M KRW", "50M-80M KRW", "ordered_band", "3", "1", "Upper mainstream and entry premium band."),
    ("budget_80_120m", "budget_band", "", "80M-120M KRW", "80M-120M KRW", "ordered_band", "4", "1", "Premium band."),
    ("budget_120m_plus", "budget_band", "", "120M+ KRW", "120M+ KRW", "ordered_band", "5", "1", "High premium band."),
    ("finance_cash", "financing_preference", "", "Cash", "Cash", "leaf", "1", "1", "Cash purchase preference."),
    ("finance_loan", "financing_preference", "", "Loan", "Loan", "leaf", "2", "1", "Loan finance preference."),
    ("finance_lease", "financing_preference", "", "Lease", "Lease", "leaf", "3", "1", "Lease preference."),
    ("finance_installment", "financing_preference", "", "Installment", "Installment", "leaf", "4", "1", "Installment preference."),
    ("finance_undecided", "financing_preference", "", "Undecided", "Undecided", "leaf", "5", "1", "Financing not decided."),
    ("payment_low", "monthly_payment_tolerance", "", "Low Monthly Payment", "Low Monthly Payment", "ordered_band", "1", "1", "Payment-sensitive range."),
    ("payment_mid", "monthly_payment_tolerance", "", "Middle Monthly Payment", "Middle Monthly Payment", "ordered_band", "2", "1", "Moderate payment tolerance."),
    ("payment_high", "monthly_payment_tolerance", "", "High Monthly Payment", "High Monthly Payment", "ordered_band", "3", "1", "High payment tolerance."),
    ("total_cost_high", "total_cost_sensitivity", "", "High Total Cost Sensitivity", "High Total Cost Sensitivity", "leaf", "1", "1", "TCO is a major constraint."),
    ("total_cost_medium", "total_cost_sensitivity", "", "Medium Total Cost Sensitivity", "Medium Total Cost Sensitivity", "leaf", "2", "1", "TCO is relevant but not dominant."),
    ("total_cost_low", "total_cost_sensitivity", "", "Low Total Cost Sensitivity", "Low Total Cost Sensitivity", "leaf", "3", "1", "Less constrained by TCO."),
    ("cycle_early_research", "replacement_cycle_stage", "", "Early Research", "Early Research", "leaf", "1", "1", "Browsing and learning stage."),
    ("cycle_active_replacement", "replacement_cycle_stage", "", "Active Replacement", "Active Replacement", "leaf", "2", "1", "Comparing shortlists and prices."),
    ("cycle_urgent_replacement", "replacement_cycle_stage", "", "Urgent Replacement", "Urgent Replacement", "leaf", "3", "1", "Needs decision soon."),
    ("cycle_postponed", "replacement_cycle_stage", "", "Postponed Replacement", "Postponed Replacement", "leaf", "4", "1", "Delayed due to budget timing or uncertainty."),
    ("current_satisfied", "current_vehicle_satisfaction", "", "Satisfied", "Satisfied", "leaf", "1", "1", "Current vehicle is acceptable."),
    ("current_neutral", "current_vehicle_satisfaction", "", "Neutral", "Neutral", "leaf", "2", "1", "No strong current pain."),
    ("current_dissatisfied", "current_vehicle_satisfaction", "", "Dissatisfied", "Dissatisfied", "leaf", "3", "1", "Replacement or switch trigger."),
    ("current_pain_point_specific", "current_vehicle_satisfaction", "", "Specific Pain Point", "Specific Pain Point", "leaf", "4", "1", "Ask the pain point."),
    ("trade_ready", "trade_in_readiness", "", "Trade-in Ready", "Trade-in Ready", "leaf", "1", "1", "Can proceed to valuation."),
    ("trade_needs_valuation", "trade_in_readiness", "", "Needs Valuation", "Needs Valuation", "leaf", "2", "1", "Needs estimate first."),
    ("trade_not_ready", "trade_in_readiness", "", "Not Ready", "Not Ready", "leaf", "3", "1", "Not yet prepared to sell."),
    ("urgency_0_3m", "decision_urgency", "", "Urgent 0-3M", "Urgent 0-3M", "ordered_band", "1", "1", "Hot decision window."),
    ("urgency_3_6m", "decision_urgency", "", "Soon 3-6M", "Soon 3-6M", "ordered_band", "2", "1", "Near-term decision."),
    ("urgency_this_year", "decision_urgency", "", "This Year", "This Year", "ordered_band", "3", "1", "Medium-term decision."),
    ("urgency_later", "decision_urgency", "", "Later", "Later", "ordered_band", "4", "1", "Low urgency."),
    ("confidence_decided", "decision_confidence", "", "Decided", "Decided", "leaf", "1", "1", "Recommendation should confirm and verify."),
    ("confidence_leaning", "decision_confidence", "", "Leaning", "Leaning", "leaf", "2", "1", "Compare top alternatives."),
    ("confidence_open", "decision_confidence", "", "Open", "Open", "leaf", "3", "1", "Explore options."),
    ("confidence_confused", "decision_confidence", "", "Confused", "Confused", "leaf", "4", "1", "Simplify decision criteria."),
    ("channel_dealer_visit", "purchase_channel_preference", "", "Dealer Visit", "Dealer Visit", "leaf", "1", "1", "Offline dealer route."),
    ("channel_online_quote", "purchase_channel_preference", "", "Online Quote", "Online Quote", "leaf", "2", "1", "Online quote route."),
    ("channel_phone_consult", "purchase_channel_preference", "", "Phone Consultation", "Phone Consultation", "leaf", "3", "1", "Phone consultation route."),
    ("channel_app_self_service", "purchase_channel_preference", "", "App Self Service", "App Self Service", "leaf", "4", "1", "Self-service guide route."),
    ("service_high", "dealer_service_priority", "", "High Service Priority", "High Service Priority", "leaf", "1", "1", "Dealer network is critical."),
    ("service_medium", "dealer_service_priority", "", "Medium Service Priority", "Medium Service Priority", "leaf", "2", "1", "Service network is relevant."),
    ("service_low", "dealer_service_priority", "", "Low Service Priority", "Low Service Priority", "leaf", "3", "1", "Service less important."),
    ("safety_high", "safety_priority", "", "High Safety Priority", "High Safety Priority", "leaf", "1", "1", "Safety evidence needed."),
    ("cargo_high", "cargo_space_need", "", "High Cargo Need", "High Cargo Need", "leaf", "1", "1", "Large storage need."),
    ("seat_6_7", "seating_need", "", "Six or Seven Seats", "Six or Seven Seats", "leaf", "3", "1", "MPV or three-row SUV signal."),
    ("seat_8_plus", "seating_need", "", "Eight Plus Seats", "Eight Plus Seats", "leaf", "4", "1", "Large MPV or van signal."),
    ("tech_high", "technology_priority", "", "High Technology Priority", "High Technology Priority", "leaf", "1", "1", "Tech and ADAS matter."),
    ("comfort_high", "comfort_priority", "", "High Comfort Priority", "High Comfort Priority", "leaf", "1", "1", "Comfort and quietness matter."),
    ("origin_domestic_pref", "brand_origin_preference", "", "Domestic Preference", "Domestic Preference", "leaf", "1", "1", "Prefers domestic brands."),
    ("origin_import_pref", "brand_origin_preference", "", "Import Preference", "Import Preference", "leaf", "2", "1", "Prefers import brands."),
    ("origin_neutral", "brand_origin_preference", "", "Origin Neutral", "Origin Neutral", "leaf", "3", "1", "No origin bias."),
    ("eco_high", "environmental_orientation", "", "High Environmental Orientation", "High Environmental Orientation", "leaf", "1", "1", "EV HEV openness."),
    ("resale_high", "resale_value_sensitivity", "", "High Resale Sensitivity", "High Resale Sensitivity", "leaf", "1", "1", "Depreciation matters."),
    ("maintenance_high", "maintenance_cost_sensitivity", "", "High Maintenance Cost Sensitivity", "High Maintenance Cost Sensitivity", "leaf", "1", "1", "Maintenance cost matters."),
]


BEHAVIOR_CONCEPT_EXTENSIONS = [
    ("awareness_state", "behavior_relation", "Awareness State", "Awareness State", "1", "state", "funnel", "positive", "low", "Superclass for knowing or not knowing a vehicle brand or model.", "1", "Top funnel concept."),
    ("aware_of", "awareness_state", "Aware Of", "Aware Of", "2", "state", "current", "positive", "low", "Actor knows the object exists.", "1", "Basic awareness."),
    ("unaware_of", "awareness_state", "Unaware Of", "Unaware Of", "2", "state", "current", "negative", "low", "Actor does not know the object exists.", "1", "Top funnel gap."),
    ("shortlist_state", "consideration_state", "Shortlist State", "Shortlist State", "2", "state", "shopping_cycle", "positive", "medium", "Object is placed in a ranked or unranked shortlist.", "1", "More specific than broad consideration."),
    ("first_choice", "shortlist_state", "First Choice", "First Choice", "3", "state", "current_cycle", "positive", "high", "Object is the current first choice.", "1", "Strong preference signal."),
    ("second_choice", "shortlist_state", "Second Choice", "Second Choice", "3", "state", "current_cycle", "positive", "medium", "Object is a backup or second choice.", "1", "Alternative path signal."),
    ("cross_shopping", "benchmarking", "Cross Shopping", "Cross Shopping", "3", "event", "current_cycle", "positive", "medium", "Actor compares objects across brands segments or powertrains.", "1", "Competitive-set behavior."),
    ("dealer_engagement", "behavior_relation", "Dealer Engagement", "Dealer Engagement", "1", "event", "shopping_cycle", "positive", "medium", "Superclass for dealer contact quote or visit behaviors.", "1", "Sales activation bridge."),
    ("requested_quote", "dealer_engagement", "Requested Quote", "Requested Quote", "2", "event", "current_cycle", "positive", "high", "Actor requested a price or purchase quote.", "1", "High-intent signal."),
    ("visited_dealer", "dealer_engagement", "Visited Dealer", "Visited Dealer", "2", "event", "last_12m", "positive", "high", "Actor visited a dealer or showroom.", "1", "Offline engagement signal."),
    ("booked_consultation", "dealer_engagement", "Booked Consultation", "Booked Consultation", "2", "event", "near_future", "positive", "very_high", "Actor booked a consultation or appointment.", "1", "Near-conversion signal."),
    ("lead_state", "behavior_relation", "Lead State", "Lead State", "1", "state", "current", "positive", "medium", "Operational state for campaign or guide prioritization.", "1", "Derived from intent and engagement."),
    ("cold_lead", "lead_state", "Cold Lead", "Cold Lead", "2", "state", "current", "positive", "low", "Low immediate conversion likelihood.", "1", "Educate or nurture."),
    ("warm_lead", "lead_state", "Warm Lead", "Warm Lead", "2", "state", "current", "positive", "medium", "Moderate conversion likelihood.", "1", "Compare and qualify."),
    ("hot_lead", "lead_state", "Hot Lead", "Hot Lead", "2", "state", "current", "positive", "very_high", "High immediate conversion likelihood.", "1", "Actionable follow-up."),
    ("switching_state", "behavior_relation", "Switching State", "Switching State", "1", "state", "shopping_cycle", "neutral", "medium", "Relationship to keeping or switching from current brand.", "1", "Conquest and retention frame."),
    ("loyal_to_current_brand", "switching_state", "Loyal To Current Brand", "Loyal To Current Brand", "2", "state", "current", "positive", "medium", "Actor prefers to remain with current brand.", "1", "Retention signal."),
    ("open_to_switch", "switching_state", "Open To Switch", "Open To Switch", "2", "state", "current_cycle", "positive", "medium", "Actor is open to switching brands.", "1", "Conquest signal."),
    ("intends_to_switch", "switching_state", "Intends To Switch", "Intends To Switch", "2", "intent", "forward", "positive", "high", "Actor intends to move away from current brand.", "1", "Strong conquest signal."),
    ("postponed_purchase", "purchase_intent", "Postponed Purchase", "Postponed Purchase", "2", "state", "forward", "negative", "medium", "Actor wants to purchase but has delayed the decision.", "1", "Barrier diagnosis."),
    ("budget_blocked", "postponed_purchase", "Budget Blocked", "Budget Blocked", "3", "state", "current_cycle", "negative", "high", "Purchase is delayed mainly by budget or affordability.", "1", "Offer or downshift path."),
    ("charging_blocked", "postponed_purchase", "Charging Blocked", "Charging Blocked", "3", "state", "current_cycle", "negative", "medium", "EV purchase is delayed by charging feasibility.", "1", "EV barrier path."),
    ("service_network_blocked", "postponed_purchase", "Service Network Blocked", "Service Network Blocked", "3", "state", "current_cycle", "negative", "medium", "Purchase is delayed by service or dealer network concern.", "1", "Import/premium barrier path."),
    ("financing_behavior", "behavior_relation", "Financing Behavior", "Financing Behavior", "1", "event", "shopping_cycle", "positive", "medium", "Superclass for finance quote loan lease or payment exploration.", "1", "Offer bridge."),
    ("requested_financing", "financing_behavior", "Requested Financing", "Requested Financing", "2", "event", "current_cycle", "positive", "high", "Actor requested or explored financing terms.", "1", "High purchase-intent signal."),
    ("lease_interest", "financing_behavior", "Lease Interest", "Lease Interest", "2", "intent", "current_cycle", "positive", "medium", "Actor is interested in lease or subscription-like payment.", "1", "Payment preference signal."),
    ("recommendation_response", "behavior_relation", "Recommendation Response", "Recommendation Response", "1", "event", "conversation", "neutral", "medium", "How the user responds to guide recommendations.", "1", "Autoguide conversation state."),
    ("accepts_recommendation", "recommendation_response", "Accepts Recommendation", "Accepts Recommendation", "2", "event", "conversation", "positive", "high", "User accepts a suggested option or next action.", "1", "Proceed to action."),
    ("asks_for_alternative", "recommendation_response", "Asks For Alternative", "Asks For Alternative", "2", "event", "conversation", "neutral", "medium", "User asks for another option.", "1", "Broaden or pivot shortlist."),
    ("rejects_recommendation", "recommendation_response", "Rejects Recommendation", "Rejects Recommendation", "2", "event", "conversation", "negative", "medium", "User rejects a suggested option.", "1", "Capture reason and adjust."),
]


BEHAVIOR_PHRASE_EXTENSIONS = [
    ("phrase_ext_0001", "aware_of", "knows this model", "knows this model", "normalized_phrase", "guide", "1", "Awareness wording."),
    ("phrase_ext_0002", "unaware_of", "never heard of it", "never heard of it", "normalized_phrase", "guide", "1", "Awareness gap wording."),
    ("phrase_ext_0003", "first_choice", "first choice", "first choice", "normalized_phrase", "survey", "1", "Ranked shortlist wording."),
    ("phrase_ext_0004", "second_choice", "second choice", "second choice", "normalized_phrase", "survey", "1", "Backup choice wording."),
    ("phrase_ext_0005", "cross_shopping", "comparing with", "comparing with", "normalized_phrase", "guide", "1", "Comparison wording."),
    ("phrase_ext_0006", "requested_quote", "requested a quote", "requested a quote", "normalized_phrase", "sales", "1", "Quote lead signal."),
    ("phrase_ext_0007", "visited_dealer", "visited a showroom", "visited a showroom", "normalized_phrase", "sales", "1", "Dealer visit signal."),
    ("phrase_ext_0008", "booked_consultation", "booked a consultation", "booked a consultation", "normalized_phrase", "sales", "1", "Appointment signal."),
    ("phrase_ext_0009", "cold_lead", "just browsing", "just browsing", "normalized_phrase", "guide", "1", "Low urgency signal."),
    ("phrase_ext_0010", "warm_lead", "seriously considering", "seriously considering", "normalized_phrase", "guide", "1", "Moderate urgency signal."),
    ("phrase_ext_0011", "hot_lead", "ready to buy soon", "ready to buy soon", "normalized_phrase", "guide", "1", "High urgency signal."),
    ("phrase_ext_0012", "loyal_to_current_brand", "want to stay with the same brand", "want to stay with the same brand", "normalized_phrase", "guide", "1", "Retention wording."),
    ("phrase_ext_0013", "open_to_switch", "open to other brands", "open to other brands", "normalized_phrase", "guide", "1", "Conquest wording."),
    ("phrase_ext_0014", "intends_to_switch", "want to switch brands", "want to switch brands", "normalized_phrase", "guide", "1", "Switching wording."),
    ("phrase_ext_0015", "postponed_purchase", "postponed buying", "postponed buying", "normalized_phrase", "survey", "1", "Delayed purchase wording."),
    ("phrase_ext_0016", "budget_blocked", "too expensive right now", "too expensive right now", "normalized_phrase", "guide", "1", "Budget barrier wording."),
    ("phrase_ext_0017", "charging_blocked", "charging is difficult", "charging is difficult", "normalized_phrase", "guide", "1", "EV barrier wording."),
    ("phrase_ext_0018", "service_network_blocked", "service network worries me", "service network worries me", "normalized_phrase", "guide", "1", "Service barrier wording."),
    ("phrase_ext_0019", "requested_financing", "checked financing terms", "checked financing terms", "normalized_phrase", "sales", "1", "Finance signal."),
    ("phrase_ext_0020", "lease_interest", "interested in leasing", "interested in leasing", "normalized_phrase", "sales", "1", "Lease interest."),
    ("phrase_ext_0021", "accepts_recommendation", "that works for me", "that works for me", "normalized_phrase", "conversation", "1", "Guide acceptance."),
    ("phrase_ext_0022", "asks_for_alternative", "show me another option", "show me another option", "normalized_phrase", "conversation", "1", "Guide alternative request."),
    ("phrase_ext_0023", "rejects_recommendation", "not what I want", "not what I want", "normalized_phrase", "conversation", "1", "Guide rejection."),
]


ACTOR_OBJECT_FIT_RULES = [
    ("fit_0001", "children_presence", "preschool_child|school_age_child", "family_vehicle_shortlist", "model_master", "family_use_flag", "1", "Prioritize family SUV MPV and safety/cargo questions.", "Family audience segmentation.", "Do not infer children without evidence."),
    ("fit_0002", "seating_need", "seat_6_7|seat_8_plus", "family_vehicle_shortlist", "model_master", "seat_count", "6|7|8|9", "Filter toward three-row SUV MPV or van options.", "Large-family or people-mover demand.", "Seat count must be checked by trim."),
    ("fit_0003", "cargo_space_need", "cargo_high", "family_vehicle_shortlist", "model_master", "body_type", "suv|mpv", "Ask cargo use case and avoid compact sedans first.", "Lifestyle and leisure targeting.", "Cargo need can coexist with sedan preference."),
    ("fit_0004", "parking_charging_feasibility", "home_charging_ready", "ev_fit_check", "model_master", "ev_flag", "1", "Keep EV in shortlist and ask range/charging speed.", "EV-ready segment.", "Charging readiness is necessary but not sufficient."),
    ("fit_0005", "parking_charging_feasibility", "public_only|shared_parking_limited", "charging_blocked", "model_master", "hybrid_flag", "1", "Compare HEV or efficient ICE alternatives before EV push.", "EV barrier segment.", "Do not exclude EV if workplace charging exists."),
    ("fit_0006", "budget_band", "budget_under_30m|budget_30_50m", "value_barrier_resolution", "model_master", "price_band", "entry_value|mainstream_compact|mainstream_family", "Start with value and total-cost path.", "Value-constrained audience.", "Price bands are not quotes."),
    ("fit_0007", "budget_band", "budget_80_120m|budget_120m_plus", "premium_upgrade_compare", "model_master", "premium_flag", "1", "Premium options can be shown after needs check.", "Premium audience sizing.", "Budget does not imply premium preference."),
    ("fit_0008", "brand_origin_preference", "import_pref", "premium_upgrade_compare", "model_master", "domestic_import_flag", "import", "Include import service and warranty comparison.", "Import preference targeting.", "Avoid assuming import equals premium."),
    ("fit_0009", "brand_origin_preference", "domestic_pref", "brand_conquest_defense", "model_master", "domestic_import_flag", "domestic", "Lead with domestic fit and service network.", "Domestic brand defense.", "Show import only when user asks or fit is strong."),
    ("fit_0010", "safety_priority", "safety_high", "family_vehicle_shortlist", "model_master", "adas_level", "high", "Ask safety priorities and show evidence-backed fields only.", "Safety-message audience.", "No unsupported safety superiority claims."),
    ("fit_0011", "technology_priority", "tech_high", "ev_fit_check", "model_master", "adas_level", "high", "Highlight tech ADAS charging and connected features.", "Tech-forward segment.", "Technology feature availability varies by trim."),
    ("fit_0012", "dealer_service_priority", "service_high", "premium_upgrade_compare", "brand_master", "service_network_tier", "high|wide", "Weigh service network heavily in import comparisons.", "Service-risk barrier diagnosis.", "Need current service-network data before strong claims."),
    ("fit_0013", "maintenance_cost_sensitivity", "maintenance_high", "value_barrier_resolution", "model_master", "domestic_import_flag", "domestic", "Discuss ownership cost and service accessibility.", "Cost-sensitive retention or conquest.", "Use as a prompt not a hard exclusion."),
    ("fit_0014", "resale_value_sensitivity", "resale_high", "benchmark_shopper_compare", "brand_master", "brand_id", "known_resale_reference", "Add resale/depreciation evidence slot.", "Resale-sensitive audience.", "Dictionary does not contain resale data yet."),
    ("fit_0015", "replacement_cycle_stage", "urgent_replacement", "hot_lead", "model_master", "status", "active", "Prioritize available mainstream choices and dealer action.", "High urgency campaign cell.", "Availability must be checked outside dictionary."),
]


BEHAVIOR_OBJECT_ACTION_PATTERNS = [
    ("abo_0001", "family_with_young_children", "plans_to_purchase_within_1y", "family_use_flag=1|seat_count>=6", "Family-upgrade intent.", "Family SUV MPV campaign cell.", "Ask seating cargo parking budget.", "Need family stage or child presence."),
    ("abo_0002", "ev_ready", "actively_considering", "ev_flag=1", "EV shortlist is plausible.", "EV adoption campaign cell.", "Ask charging access daily distance budget.", "Need charging feasibility."),
    ("abo_0003", "price_high", "budget_blocked", "price_band=entry_value|mainstream_compact", "Budget barrier path.", "Offer and value campaign cell.", "Show total-cost and trim tradeoffs.", "Need explicit budget or price barrier evidence."),
    ("abo_0004", "brand_open", "cross_shopping", "competitor_models not empty", "Active cross-shopper.", "Conquest content cell.", "Show comparison by chosen criteria.", "Need shortlist models."),
    ("abo_0005", "origin_import_pref", "plans_to_purchase_within_1y", "domestic_import_flag=import", "Import-oriented near-term intender.", "Import premium or import mainstream target.", "Ask service priority and ownership cost tolerance.", "Avoid import equals premium assumption."),
    ("abo_0006", "current_dissatisfied", "intends_to_switch", "brand_id known", "Switching opportunity.", "Conquest or retention risk cell.", "Ask current pain point then compare fixes.", "Separate product pain from dealer pain."),
    ("abo_0007", "service_high", "service_network_blocked", "service_network_tier=limited", "Service concern barrier.", "Dealer/service reassurance cell.", "Surface service network evidence or alternatives.", "Need current network evidence."),
    ("abo_0008", "confidence_decided", "requested_quote", "first_choice", "Late-stage purchase path.", "Sales handoff cell.", "Confirm fit and route to quote/dealer.", "Do not add unnecessary options."),
    ("abo_0009", "confidence_confused", "asks_for_alternative", "model_master", "Needs criteria simplification.", "Education content cell.", "Ask top two tradeoffs and narrow choices.", "Avoid too many recommendations."),
    ("abo_0010", "tech_high", "benchmarking", "adas_level=high|ev_flag=1", "Tech-forward benchmarker.", "Tech message test cell.", "Compare tech features by trim.", "Feature availability requires trim data."),
]


GUIDE_SLOT_POLICY = [
    ("slot_budget_band", "budget_band", "budget_blocked", "price_band", "Ask when user asks for recommendation or price/value tradeoff.", "Optional for broad market analysis.", "Avoid inferring from income in user-facing output.", "What budget range should I stay within.", "Filter price bands and explain tradeoffs.", "Budget is a range not a financing approval."),
    ("slot_timing", "decision_urgency", "plans_to_purchase_within_1y", "status", "Ask when intent is present but timing is missing.", "Optional for browsing queries.", "Avoid pressure language.", "When are you hoping to decide.", "Classify lead temperature.", "Timing is self-reported intent."),
    ("slot_current_vehicle", "ownership_stage", "owns_currently", "brand_id", "Ask when replacement or conquest logic matters.", "Optional for first-car buyers.", "Avoid assuming dissatisfaction.", "What are you driving now if anything.", "Retention conquest and pain-point routing.", "Current vehicle may be sensitive in public demos."),
    ("slot_family_use", "children_presence", "family_vehicle_shortlist", "family_use_flag", "Ask when family SUV MPV or seating need appears.", "Optional for solo commuter queries.", "Do not infer children from age.", "Will this car often carry family or children.", "Family-fit filtering.", "Family status should be user supplied."),
    ("slot_seating", "seating_need", "family_vehicle_shortlist", "seat_count", "Ask when MPV SUV or family use appears.", "Optional for sedan comparison.", "Avoid assuming larger is better.", "How many seats do you actually need.", "Seat-count filtering.", "Seat count can vary by trim."),
    ("slot_charging", "parking_charging_feasibility", "charging_blocked", "ev_flag", "Ask before EV recommendation.", "Optional for non-EV paths.", "Do not infer home charging from housing only.", "Can you charge at home or work.", "EV feasibility routing.", "Charging access is a feasibility constraint."),
    ("slot_service_priority", "dealer_service_priority", "service_network_blocked", "service_network_tier", "Ask for import premium or rural/region-sensitive comparison.", "Optional for domestic mainstream shortlist.", "Do not claim network coverage without data.", "How important is nearby service support.", "Service-risk weighting.", "Needs current dealer-network data."),
    ("slot_tradeoff", "decision_confidence", "asks_for_alternative", "competitor_models", "Ask when user is open or confused.", "Optional when user is decided.", "Do not overload with every criterion.", "What matters most among price space safety fuel and brand.", "Shortlist ranking criteria.", "Use one or two criteria first."),
    ("slot_channel", "purchase_channel_preference", "booked_consultation", "brand_id", "Ask when next action is quote dealer or consultation.", "Optional during analysis-only mode.", "Do not force sales handoff.", "Would you prefer an online quote or dealer visit.", "Next-best-action routing.", "Keep user control visible."),
]


def read_csv_rows(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader), list(reader.fieldnames or [])


def write_csv_rows(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_unique(rows: list[dict[str, str]], pk: str, label: str, issues: list[str]) -> None:
    seen: set[str] = set()
    for i, row in enumerate(rows, start=2):
        value = (row.get(pk) or "").strip()
        if not value:
            issues.append(f"{label}: missing primary key {pk} at CSV line {i}.")
            continue
        if value in seen:
            issues.append(f"{label}: duplicate primary key {pk}={value}.")
        seen.add(value)


def load_and_validate_packages(issues: list[str]) -> dict[str, dict[str, list[dict[str, str]]]]:
    packages: dict[str, dict[str, list[dict[str, str]]]] = {}
    for package_name, spec in PACKAGE_SPECS.items():
        package_dir = ASSET_ROOT / package_name
        schema_path = package_dir / "schema.json"
        if not schema_path.exists():
            issues.append(f"{package_name}: missing schema.json.")
            continue
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        packages[package_name] = {}
        for entity, pk in spec["entities"].items():
            csv_path = package_dir / f"{entity}.csv"
            if not csv_path.exists():
                issues.append(f"{package_name}/{entity}: missing CSV.")
                continue
            rows, fields = read_csv_rows(csv_path)
            expected_fields = schema.get("entities", {}).get(entity, {}).get("fields", [])
            if expected_fields and fields != expected_fields:
                issues.append(f"{package_name}/{entity}: fields differ from schema.")
            validate_unique(rows, pk, f"{package_name}/{entity}", issues)
            packages[package_name][entity] = rows
    return packages


def build_translator_seed() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for item in TRANSLATOR_CONCEPTS:
        rows.append(
            {
                "concept_id": item["concept_id"],
                "label": item["label"],
                "role": item["role"],
                "definition": item["definition"],
                "source_package": "ci-request-translator",
                "agency_relevance": item["agency_relevance"],
                "autoguide_relevance": item["autoguide_relevance"],
                "status": "absorbed_seed",
            }
        )
    return rows


def build_geusanca_seed() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for item in GEUSANCA_CONCEPTS:
        rows.append(
            {
                "concept_id": item["concept_id"],
                "label": item["label"],
                "role": item["role"],
                "definition": item["definition"],
                "source_evidence": item["source_evidence"],
                "agency_use": item["agency_use"],
                "autoguide_use": item["autoguide_use"],
                "status": "absorbed_seed",
            }
        )
    return rows


def build_crosswalk_rows() -> list[dict[str, str]]:
    return [
        {
            "concept_id": concept_id,
            "local_layer": layer,
            "local_entity": entity,
            "local_id_or_field": local_id,
            "mapping_strength": strength,
            "use_scope": scope,
            "notes": notes,
        }
        for concept_id, layer, entity, local_id, strength, scope, notes in CONCEPT_CROSSWALK
    ]


def build_targeting_rows() -> list[dict[str, str]]:
    return TARGETING_SEGMENTS


def build_feature_rows() -> list[dict[str, str]]:
    return [
        {
            "feature_id": feature_id,
            "source_layer": layer,
            "raw_input": raw_input,
            "canonical_output": canonical_output,
            "model_use": model_use,
            "agent_use": agent_use,
            "transformation": transformation,
            "validation_rule": validation_rule,
        }
        for feature_id, layer, raw_input, canonical_output, model_use, agent_use, transformation, validation_rule in FEATURE_BLUEPRINTS
    ]


def build_dialogue_rows() -> list[dict[str, str]]:
    return [
        {
            "frame_id": frame_id,
            "trigger_concepts": trigger_concepts,
            "required_slots": required_slots,
            "response_goal": response_goal,
            "disallowed_claims": disallowed_claims,
            "next_best_action": next_best_action,
        }
        for frame_id, trigger_concepts, required_slots, response_goal, disallowed_claims, next_best_action in DIALOGUE_FRAMES
    ]


def build_questionnaire_rows() -> list[dict[str, str]]:
    return [
        {
            "source_variable": source_variable,
            "concept_id": concept_id,
            "layer": layer,
            "canonical_slot": canonical_slot,
            "description": description,
            "source_status": source_status,
        }
        for source_variable, concept_id, layer, canonical_slot, description, source_status in QUESTIONNAIRE_MAP
    ]


def build_tri_state_rows() -> list[dict[str, str]]:
    return TRI_STATE_MODEL


def build_public_app_field_rows() -> list[dict[str, str]]:
    return [
        {
            "app_field": app_field,
            "public_use_source_field": source_field,
            "concept_id": concept_id,
            "layer": layer,
            "tri_state": tri_state,
            "meaning": meaning,
            "app_use": app_use,
        }
        for app_field, source_field, concept_id, layer, tri_state, meaning, app_use in PUBLIC_APP_FIELD_MAP
    ]


def build_model_strategy_rows() -> list[dict[str, str]]:
    return MODEL_STRATEGY_BLUEPRINTS


def build_temporal_construct_rows() -> list[dict[str, str]]:
    return TEMPORAL_CONSTRUCTS


def build_item_construct_rows() -> list[dict[str, str]]:
    return [
        {
            "item_id": item_id,
            "item_label": item_label,
            "frame_id": frame_id,
            "construct_id": construct_id,
            "measurement_role": measurement_role,
            "strength_hint": strength_hint,
            "year_rule": year_rule,
            "notes": notes,
        }
        for item_id, item_label, frame_id, construct_id, measurement_role, strength_hint, year_rule, notes in ITEM_CONSTRUCT_MEMBERSHIP
    ]


def build_actor_attribute_extension_rows() -> list[dict[str, str]]:
    fields = [
        "attribute_id",
        "attribute_name",
        "attribute_name_ko",
        "attribute_group",
        "data_type",
        "ontology_role",
        "comparable_flag",
        "hierarchical_flag",
        "description",
        "example_values",
        "notes",
    ]
    return [dict(zip(fields, row)) for row in ACTOR_ATTRIBUTE_EXTENSIONS]


def build_actor_value_extension_rows() -> list[dict[str, str]]:
    fields = [
        "value_id",
        "attribute_id",
        "parent_value_id",
        "value_name",
        "value_name_ko",
        "value_type",
        "sort_order",
        "active_flag",
        "notes",
    ]
    return [dict(zip(fields, row)) for row in ACTOR_VALUE_EXTENSIONS]


def build_behavior_concept_extension_rows() -> list[dict[str, str]]:
    fields = [
        "behavior_id",
        "parent_behavior_id",
        "behavior_name",
        "behavior_name_ko",
        "behavior_level",
        "behavior_axis",
        "time_window",
        "polarity",
        "intensity",
        "formal_definition",
        "active_flag",
        "notes",
    ]
    return [dict(zip(fields, row)) for row in BEHAVIOR_CONCEPT_EXTENSIONS]


def build_behavior_phrase_extension_rows() -> list[dict[str, str]]:
    fields = [
        "phrase_id",
        "behavior_id",
        "phrase_name",
        "phrase_name_ko",
        "phrase_type",
        "source_context",
        "active_flag",
        "notes",
    ]
    return [dict(zip(fields, row)) for row in BEHAVIOR_PHRASE_EXTENSIONS]


def build_actor_object_fit_rows() -> list[dict[str, str]]:
    fields = [
        "rule_id",
        "actor_attribute_id",
        "actor_value_signal",
        "behavior_trigger",
        "object_entity",
        "object_field",
        "object_value_signal",
        "guide_use",
        "analysis_use",
        "caution",
    ]
    return [dict(zip(fields, row)) for row in ACTOR_OBJECT_FIT_RULES]


def build_behavior_object_action_rows() -> list[dict[str, str]]:
    fields = [
        "pattern_id",
        "actor_signal",
        "behavior_id",
        "object_signal",
        "guide_interpretation",
        "agency_interpretation",
        "next_best_action",
        "evidence_requirement",
    ]
    return [dict(zip(fields, row)) for row in BEHAVIOR_OBJECT_ACTION_PATTERNS]


def build_guide_slot_policy_rows() -> list[dict[str, str]]:
    fields = [
        "slot_id",
        "source_attribute_id",
        "linked_behavior_id",
        "linked_object_field",
        "ask_when",
        "optional_when",
        "avoid_when",
        "user_facing_question",
        "internal_use",
        "caution",
    ]
    return [dict(zip(fields, row)) for row in GUIDE_SLOT_POLICY]


def validate_generated_assets(
    packages: dict[str, dict[str, list[dict[str, str]]]],
    translator_rows: list[dict[str, str]],
    geusanca_rows: list[dict[str, str]],
    crosswalk_rows: list[dict[str, str]],
    questionnaire_rows: list[dict[str, str]],
    public_field_rows: list[dict[str, str]],
    actor_attribute_ext_rows: list[dict[str, str]],
    actor_value_ext_rows: list[dict[str, str]],
    behavior_concept_ext_rows: list[dict[str, str]],
    behavior_phrase_ext_rows: list[dict[str, str]],
    actor_object_fit_rows: list[dict[str, str]],
    behavior_object_action_rows: list[dict[str, str]],
    guide_slot_policy_rows: list[dict[str, str]],
    issues: list[str],
) -> None:
    concept_ids = {row["concept_id"] for row in translator_rows} | {row["concept_id"] for row in geusanca_rows}
    base_actor_ids = {
        row.get("attribute_id", "")
        for row in packages.get("consumer_market_actor_dictionary", {}).get("actor_attribute_master", [])
    }
    ext_actor_ids = {row["attribute_id"] for row in actor_attribute_ext_rows}
    base_actor_value_ids = {
        row.get("value_id", "")
        for row in packages.get("consumer_market_actor_dictionary", {}).get("actor_value_taxonomy", [])
    }
    ext_actor_value_ids = {row["value_id"] for row in actor_value_ext_rows}
    base_behavior_ids = {
        row.get("behavior_id", "")
        for row in packages.get("consumer_market_behavior_ontology", {}).get("behavior_concept_master", [])
    }
    ext_behavior_ids = {row["behavior_id"] for row in behavior_concept_ext_rows}
    all_actor_ids = base_actor_ids | ext_actor_ids
    all_behavior_ids = base_behavior_ids | ext_behavior_ids
    all_object_entities = {"brand_master", "model_master", "model_aliases", "trim_variant_map"}

    duplicate_actor_ids = base_actor_ids & ext_actor_ids
    if duplicate_actor_ids:
        issues.append(f"actor_attribute_extensions: duplicate base attribute ids {sorted(duplicate_actor_ids)}.")
    duplicate_value_ids = base_actor_value_ids & ext_actor_value_ids
    if duplicate_value_ids:
        issues.append(f"actor_value_extensions: duplicate base value ids {sorted(duplicate_value_ids)}.")
    duplicate_behavior_ids = base_behavior_ids & ext_behavior_ids
    if duplicate_behavior_ids:
        issues.append(f"behavior_concept_extensions: duplicate base behavior ids {sorted(duplicate_behavior_ids)}.")

    for row in actor_value_ext_rows:
        if row["attribute_id"] not in all_actor_ids:
            issues.append(f"actor_value_extensions: unknown attribute_id {row['attribute_id']}.")

    for row in behavior_concept_ext_rows:
        parent = row.get("parent_behavior_id", "")
        if parent and parent not in all_behavior_ids:
            issues.append(f"behavior_concept_extensions: unknown parent_behavior_id {parent}.")

    for row in behavior_phrase_ext_rows:
        if row["behavior_id"] not in all_behavior_ids:
            issues.append(f"behavior_phrase_extensions: unknown behavior_id {row['behavior_id']}.")

    for row in actor_object_fit_rows:
        if row["actor_attribute_id"] not in all_actor_ids:
            issues.append(f"actor_object_fit_rules: unknown actor_attribute_id {row['actor_attribute_id']}.")
        if row["object_entity"] not in all_object_entities:
            issues.append(f"actor_object_fit_rules: unknown object_entity {row['object_entity']}.")

    for row in behavior_object_action_rows:
        if row["behavior_id"] not in all_behavior_ids:
            issues.append(f"behavior_object_action_patterns: unknown behavior_id {row['behavior_id']}.")

    for row in guide_slot_policy_rows:
        if row["source_attribute_id"] not in all_actor_ids:
            issues.append(f"guide_slot_policy: unknown source_attribute_id {row['source_attribute_id']}.")
    for row in crosswalk_rows:
        concept_id = row["concept_id"]
        if concept_id not in concept_ids:
            issues.append(f"concept_crosswalk: unknown concept_id {concept_id}.")
        layer = row["local_layer"]
        entity = row["local_entity"]
        local_id = row["local_id_or_field"]
        if layer == "translator_only":
            continue
        if row["mapping_strength"] in {"schema", "attribute", "related"}:
            continue
        package_name = {
            "actor": "consumer_market_actor_dictionary",
            "behavior": "consumer_market_behavior_ontology",
            "object": "automobile_attribute_dictionary",
        }.get(layer)
        if not package_name:
            issues.append(f"concept_crosswalk: unsupported local_layer {layer}.")
            continue
        entity_rows = packages.get(package_name, {}).get(entity, [])
        id_fields = {
            "actor_attribute_master": "attribute_id",
            "actor_value_taxonomy": "value_id",
            "behavior_concept_master": "behavior_id",
            "behavior_phrase_map": "phrase_id",
            "brand_master": "brand_id",
            "model_master": "model_id",
        }
        id_field = id_fields.get(entity)
        if id_field and local_id not in {item.get(id_field, "") for item in entity_rows}:
            issues.append(f"concept_crosswalk: {concept_id} references missing {entity}.{id_field}={local_id}.")

    for row in questionnaire_rows:
        if row["concept_id"] not in concept_ids:
            issues.append(f"questionnaire_variable_map_seed: unknown concept_id {row['concept_id']}.")

    for row in public_field_rows:
        if row["concept_id"] not in concept_ids and row["concept_id"] != "survey_year":
            issues.append(f"public_use_app_field_map: unknown concept_id {row['concept_id']}.")


def build_manifest_payload(
    packages: dict[str, dict[str, list[dict[str, str]]]],
    issues: list[str],
    generated_at: str,
    files: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    package_counts: dict[str, dict[str, int]] = {}
    for package_name, entities in packages.items():
        package_counts[package_name] = {entity: len(rows) for entity, rows in entities.items()}

    return {
        "package_name": "auto_market_knowledge_assets",
        "version": "0.3.0",
        "generated_at": generated_at,
        "owner_repo": "AutoInsight",
        "intended_apps": ["agency", "autoguide", "automobile_purchase_prediction"],
        "source_packages": list(PACKAGE_SPECS.keys()),
        "generated_layers": [
            "reusable_ci_concepts",
            "agency_autoguide",
        ],
        "counts": {
            **package_counts,
            "reusable_ci_concepts": len(TRANSLATOR_CONCEPTS),
            "geusanca_concepts": len(GEUSANCA_CONCEPTS),
            "concept_crosswalk": len(CONCEPT_CROSSWALK),
            "targeting_segments": len(TARGETING_SEGMENTS),
            "feature_blueprints": len(FEATURE_BLUEPRINTS),
            "dialogue_frames": len(DIALOGUE_FRAMES),
            "questionnaire_variable_maps": len(QUESTIONNAIRE_MAP),
            "tri_state_model": len(TRI_STATE_MODEL),
            "public_use_app_fields": len(PUBLIC_APP_FIELD_MAP),
            "model_strategy_blueprints": len(MODEL_STRATEGY_BLUEPRINTS),
            "temporal_constructs": len(TEMPORAL_CONSTRUCTS),
            "item_construct_memberships": len(ITEM_CONSTRUCT_MEMBERSHIP),
            "actor_attribute_extensions": len(ACTOR_ATTRIBUTE_EXTENSIONS),
            "actor_value_extensions": len(ACTOR_VALUE_EXTENSIONS),
            "behavior_concept_extensions": len(BEHAVIOR_CONCEPT_EXTENSIONS),
            "behavior_phrase_extensions": len(BEHAVIOR_PHRASE_EXTENSIONS),
            "actor_object_fit_rules": len(ACTOR_OBJECT_FIT_RULES),
            "behavior_object_action_patterns": len(BEHAVIOR_OBJECT_ACTION_PATTERNS),
            "guide_slot_policy": len(GUIDE_SLOT_POLICY),
        },
        "validation": {
            "status": "pass" if not issues else "warning",
            "issue_count": len(issues),
            "issues": issues,
        },
        "files": files or [],
    }


def write_manifest(
    packages: dict[str, dict[str, list[dict[str, str]]]],
    issues: list[str],
    generated_at: str,
) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    for path in sorted(ASSET_ROOT.rglob("*")):
        if path.is_file() and path.name != "asset_manifest.json":
            rel = path.relative_to(ASSET_ROOT).as_posix()
            files.append(
                {
                    "path": rel,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                }
            )

    manifest = build_manifest_payload(packages, issues, generated_at, files)
    (ASSET_ROOT / "asset_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def write_validation_report(manifest: dict[str, Any]) -> None:
    lines = [
        "# Auto Market Knowledge Asset Validation",
        "",
        f"- Generated at: {manifest['generated_at']}",
        f"- Status: {manifest['validation']['status']}",
        f"- Issue count: {manifest['validation']['issue_count']}",
        "",
        "## Counts",
        "",
    ]
    for key, value in manifest["counts"].items():
        if isinstance(value, dict):
            lines.append(f"- {key}: " + ", ".join(f"{k}={v}" for k, v in value.items()))
        else:
            lines.append(f"- {key}: {value}")
    lines.extend(["", "## Issues", ""])
    if manifest["validation"]["issues"]:
        for issue in manifest["validation"]["issues"]:
            lines.append(f"- {issue}")
    else:
        lines.append("- None")
    lines.append("")
    (APP_DIR / "validation_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    issues: list[str] = []
    REUSABLE_DIR.mkdir(parents=True, exist_ok=True)
    APP_DIR.mkdir(parents=True, exist_ok=True)
    EXT_DIR.mkdir(parents=True, exist_ok=True)

    packages = load_and_validate_packages(issues)

    translator_rows = build_translator_seed()
    geusanca_rows = build_geusanca_seed()
    crosswalk_rows = build_crosswalk_rows()
    targeting_rows = build_targeting_rows()
    feature_rows = build_feature_rows()
    dialogue_rows = build_dialogue_rows()
    questionnaire_rows = build_questionnaire_rows()
    tri_state_rows = build_tri_state_rows()
    public_field_rows = build_public_app_field_rows()
    model_strategy_rows = build_model_strategy_rows()
    temporal_construct_rows = build_temporal_construct_rows()
    item_construct_rows = build_item_construct_rows()
    actor_attribute_ext_rows = build_actor_attribute_extension_rows()
    actor_value_ext_rows = build_actor_value_extension_rows()
    behavior_concept_ext_rows = build_behavior_concept_extension_rows()
    behavior_phrase_ext_rows = build_behavior_phrase_extension_rows()
    actor_object_fit_rows = build_actor_object_fit_rows()
    behavior_object_action_rows = build_behavior_object_action_rows()
    guide_slot_policy_rows = build_guide_slot_policy_rows()

    validate_generated_assets(
        packages,
        translator_rows,
        geusanca_rows,
        crosswalk_rows,
        questionnaire_rows,
        public_field_rows,
        actor_attribute_ext_rows,
        actor_value_ext_rows,
        behavior_concept_ext_rows,
        behavior_phrase_ext_rows,
        actor_object_fit_rows,
        behavior_object_action_rows,
        guide_slot_policy_rows,
        issues,
    )

    write_csv_rows(
        REUSABLE_DIR / "translator_concept_seed.csv",
        ["concept_id", "label", "role", "definition", "source_package", "agency_relevance", "autoguide_relevance", "status"],
        translator_rows,
    )
    write_csv_rows(
        REUSABLE_DIR / "geusanca_concept_seed.csv",
        ["concept_id", "label", "role", "definition", "source_evidence", "agency_use", "autoguide_use", "status"],
        geusanca_rows,
    )
    write_csv_rows(
        APP_DIR / "concept_crosswalk.csv",
        ["concept_id", "local_layer", "local_entity", "local_id_or_field", "mapping_strength", "use_scope", "notes"],
        crosswalk_rows,
    )
    write_csv_rows(
        APP_DIR / "targeting_segments.csv",
        ["segment_id", "label", "actor_rules", "behavior_rules", "object_rules", "agency_use", "autoguide_use", "priority", "cautions"],
        targeting_rows,
    )
    write_csv_rows(
        APP_DIR / "feature_engineering_blueprint.csv",
        ["feature_id", "source_layer", "raw_input", "canonical_output", "model_use", "agent_use", "transformation", "validation_rule"],
        feature_rows,
    )
    write_csv_rows(
        APP_DIR / "autoguide_dialogue_frames.csv",
        ["frame_id", "trigger_concepts", "required_slots", "response_goal", "disallowed_claims", "next_best_action"],
        dialogue_rows,
    )
    write_csv_rows(
        APP_DIR / "questionnaire_variable_map_seed.csv",
        ["source_variable", "concept_id", "layer", "canonical_slot", "description", "source_status"],
        questionnaire_rows,
    )
    write_csv_rows(
        APP_DIR / "tri_state_model.csv",
        ["state_id", "label", "source_fields", "canonical_layers", "meaning", "agency_use", "autoguide_use", "cautions"],
        tri_state_rows,
    )
    write_csv_rows(
        APP_DIR / "public_use_app_field_map.csv",
        ["app_field", "public_use_source_field", "concept_id", "layer", "tri_state", "meaning", "app_use"],
        public_field_rows,
    )
    write_csv_rows(
        APP_DIR / "model_strategy_blueprint.csv",
        ["strategy_id", "task", "target_definition", "base_population", "recommended_features", "metric_summary", "deployment_note", "agency_use", "autoguide_use", "cautions"],
        model_strategy_rows,
    )
    write_csv_rows(
        APP_DIR / "temporal_construct_registry.csv",
        ["construct_id", "frame_id", "definition", "example_measurements", "time_variance_rule", "scoring_use", "review_rule"],
        temporal_construct_rows,
    )
    write_csv_rows(
        APP_DIR / "item_construct_membership_seed.csv",
        ["item_id", "item_label", "frame_id", "construct_id", "measurement_role", "strength_hint", "year_rule", "notes"],
        item_construct_rows,
    )
    actor_attribute_fields = [
        "attribute_id",
        "attribute_name",
        "attribute_name_ko",
        "attribute_group",
        "data_type",
        "ontology_role",
        "comparable_flag",
        "hierarchical_flag",
        "description",
        "example_values",
        "notes",
    ]
    actor_value_fields = [
        "value_id",
        "attribute_id",
        "parent_value_id",
        "value_name",
        "value_name_ko",
        "value_type",
        "sort_order",
        "active_flag",
        "notes",
    ]
    behavior_concept_fields = [
        "behavior_id",
        "parent_behavior_id",
        "behavior_name",
        "behavior_name_ko",
        "behavior_level",
        "behavior_axis",
        "time_window",
        "polarity",
        "intensity",
        "formal_definition",
        "active_flag",
        "notes",
    ]
    behavior_phrase_fields = [
        "phrase_id",
        "behavior_id",
        "phrase_name",
        "phrase_name_ko",
        "phrase_type",
        "source_context",
        "active_flag",
        "notes",
    ]
    base_actor_attributes = packages.get("consumer_market_actor_dictionary", {}).get("actor_attribute_master", [])
    base_actor_values = packages.get("consumer_market_actor_dictionary", {}).get("actor_value_taxonomy", [])
    base_behavior_concepts = packages.get("consumer_market_behavior_ontology", {}).get("behavior_concept_master", [])
    base_behavior_phrases = packages.get("consumer_market_behavior_ontology", {}).get("behavior_phrase_map", [])
    write_csv_rows(EXT_DIR / "actor_attribute_extensions.csv", actor_attribute_fields, actor_attribute_ext_rows)
    write_csv_rows(EXT_DIR / "actor_value_extensions.csv", actor_value_fields, actor_value_ext_rows)
    write_csv_rows(EXT_DIR / "behavior_concept_extensions.csv", behavior_concept_fields, behavior_concept_ext_rows)
    write_csv_rows(EXT_DIR / "behavior_phrase_extensions.csv", behavior_phrase_fields, behavior_phrase_ext_rows)
    write_csv_rows(EXT_DIR / "expanded_actor_attribute_master.csv", actor_attribute_fields, base_actor_attributes + actor_attribute_ext_rows)
    write_csv_rows(EXT_DIR / "expanded_actor_value_taxonomy.csv", actor_value_fields, base_actor_values + actor_value_ext_rows)
    write_csv_rows(EXT_DIR / "expanded_behavior_concept_master.csv", behavior_concept_fields, base_behavior_concepts + behavior_concept_ext_rows)
    write_csv_rows(EXT_DIR / "expanded_behavior_phrase_map.csv", behavior_phrase_fields, base_behavior_phrases + behavior_phrase_ext_rows)
    write_csv_rows(
        EXT_DIR / "actor_object_fit_rules.csv",
        ["rule_id", "actor_attribute_id", "actor_value_signal", "behavior_trigger", "object_entity", "object_field", "object_value_signal", "guide_use", "analysis_use", "caution"],
        actor_object_fit_rows,
    )
    write_csv_rows(
        EXT_DIR / "behavior_object_action_patterns.csv",
        ["pattern_id", "actor_signal", "behavior_id", "object_signal", "guide_interpretation", "agency_interpretation", "next_best_action", "evidence_requirement"],
        behavior_object_action_rows,
    )
    write_csv_rows(
        EXT_DIR / "guide_slot_policy.csv",
        ["slot_id", "source_attribute_id", "linked_behavior_id", "linked_object_field", "ask_when", "optional_when", "avoid_when", "user_facing_question", "internal_use", "caution"],
        guide_slot_policy_rows,
    )

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    report_manifest = build_manifest_payload(packages, issues, generated_at)
    write_validation_report(report_manifest)
    manifest = write_manifest(packages, issues, generated_at)
    print(json.dumps({"status": manifest["validation"]["status"], "issue_count": len(issues)}, indent=2))


if __name__ == "__main__":
    main()
