from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = ROOT / "assets" / "auto_market_knowledge"
EXT_DIR = ASSET_ROOT / "guide_semantic_extensions"
AGENCY_DIR = ASSET_ROOT / "agency_autoguide"
OBJECT_DIR = ASSET_ROOT / "automobile_attribute_dictionary"
OUT = ROOT / "agency_strategy_guide" / "data.js"


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def row_ids(rows: list[dict[str, str]], key: str) -> list[str]:
    return sorted(row.get(key, "") for row in rows if row.get(key, ""))


def pick(rows: list[dict[str, str]], *ids: str, key: str) -> list[dict[str, str]]:
    wanted = set(ids)
    return [row for row in rows if row.get(key) in wanted]


def compact_model(row: dict[str, str]) -> dict[str, str]:
    fields = [
        "model_id",
        "brand_id",
        "model_name",
        "model_name_ko",
        "body_type",
        "segment",
        "market_position",
        "price_band",
        "powertrain_class",
        "ev_flag",
        "hybrid_flag",
        "domestic_import_flag",
        "premium_flag",
        "family_use_flag",
        "seat_count",
        "adas_level",
        "battery_range_class",
        "competitor_models",
    ]
    return {field: row.get(field, "") for field in fields}


def sample_models(models: list[dict[str, str]], predicate, limit: int = 8) -> list[dict[str, str]]:
    return [compact_model(row) for row in models if predicate(row)][:limit]


def build_presets(models: list[dict[str, str]]) -> list[dict[str, Any]]:
    return [
        {
            "id": "family_suv_conversion",
            "label": "Family SUV Conversion",
            "objective": "Convert near-term family SUV intenders with practical confidence.",
            "actorSignals": ["children_presence", "seating_need", "safety_priority", "budget_band"],
            "actorValues": {
                "children_presence": "school_age_child",
                "seating_need": "seat_6_7",
                "safety_priority": "safety_high",
                "budget_band": "budget_50_80m",
            },
            "behaviorIds": ["plans_to_purchase_within_1y", "actively_considering", "warm_lead"],
            "objectSignals": ["family_use_flag=1", "body_type=suv|mpv", "seat_count>=6"],
            "primaryFrame": "family_vehicle_shortlist",
            "sampleModels": sample_models(
                models,
                lambda row: row.get("family_use_flag") == "1"
                and row.get("body_type") in {"suv", "mpv"}
                and int(row.get("seat_count") or 0) >= 6,
            ),
        },
        {
            "id": "premium_import_conquest",
            "label": "Premium Import Conquest",
            "objective": "Find premium import prospects and control service/cost objections.",
            "actorSignals": ["brand_origin_preference", "budget_band", "dealer_service_priority", "decision_confidence"],
            "actorValues": {
                "brand_origin_preference": "import_pref",
                "budget_band": "budget_80_120m",
                "dealer_service_priority": "service_high",
                "decision_confidence": "leaning",
            },
            "behaviorIds": ["benchmarking", "open_to_switch", "requested_quote"],
            "objectSignals": ["domestic_import_flag=import", "premium_flag=1"],
            "primaryFrame": "premium_upgrade_compare",
            "sampleModels": sample_models(
                models,
                lambda row: row.get("domestic_import_flag") == "import" and row.get("premium_flag") == "1",
            ),
        },
        {
            "id": "ev_ready_commuter",
            "label": "EV Ready Commuter",
            "objective": "Move EV-ready commuters from consideration to a feasible shortlist.",
            "actorSignals": ["parking_charging_feasibility", "technology_priority", "total_cost_sensitivity", "decision_urgency"],
            "actorValues": {
                "parking_charging_feasibility": "home_charging_ready",
                "technology_priority": "tech_high",
                "total_cost_sensitivity": "total_cost_medium",
                "decision_urgency": "soon_3_6m",
            },
            "behaviorIds": ["actively_considering", "cross_shopping", "warm_lead"],
            "objectSignals": ["ev_flag=1", "adas_level=high"],
            "primaryFrame": "ev_fit_check",
            "sampleModels": sample_models(
                models,
                lambda row: row.get("ev_flag") == "1" and row.get("adas_level") == "high",
            ),
        },
        {
            "id": "value_barrier_resolution",
            "label": "Value Barrier Resolution",
            "objective": "Recover budget-blocked shoppers with value, cost, and trim tradeoffs.",
            "actorSignals": ["budget_band", "price_sensitivity", "total_cost_sensitivity", "maintenance_cost_sensitivity"],
            "actorValues": {
                "budget_band": "budget_30_50m",
                "price_sensitivity": "high",
                "total_cost_sensitivity": "total_cost_high",
                "maintenance_cost_sensitivity": "maintenance_high",
            },
            "behaviorIds": ["budget_blocked", "postponed_purchase", "asks_for_alternative"],
            "objectSignals": ["price_band=entry_value|mainstream_compact|mainstream_family"],
            "primaryFrame": "value_barrier_resolution",
            "sampleModels": sample_models(
                models,
                lambda row: row.get("price_band") in {"entry_value", "mainstream_compact", "mainstream_family"},
            ),
        },
        {
            "id": "current_owner_switch",
            "label": "Current Owner Switch",
            "objective": "Identify switchable owners and separate product pain from service pain.",
            "actorSignals": ["current_vehicle_satisfaction", "trade_in_readiness", "brand_openness", "purchase_channel_preference"],
            "actorValues": {
                "current_vehicle_satisfaction": "dissatisfied",
                "trade_in_readiness": "needs_valuation",
                "brand_openness": "open_to_many",
                "purchase_channel_preference": "online_quote",
            },
            "behaviorIds": ["owns_currently", "intends_to_switch", "requested_quote"],
            "objectSignals": ["competitor_models not empty"],
            "primaryFrame": "brand_conquest_defense",
            "sampleModels": sample_models(models, lambda row: bool(row.get("competitor_models")), limit=10),
        },
    ]


def main() -> None:
    actor_attributes = read_csv_rows(EXT_DIR / "expanded_actor_attribute_master.csv")
    actor_values = read_csv_rows(EXT_DIR / "expanded_actor_value_taxonomy.csv")
    behavior_concepts = read_csv_rows(EXT_DIR / "expanded_behavior_concept_master.csv")
    behavior_phrases = read_csv_rows(EXT_DIR / "expanded_behavior_phrase_map.csv")
    actor_attribute_codebook = read_csv_rows(ASSET_ROOT / "consumer_market_actor_dictionary" / "attribute_codebook.csv")
    behavior_attribute_codebook = read_csv_rows(ASSET_ROOT / "consumer_market_behavior_ontology" / "attribute_codebook.csv")
    automobile_attribute_codebook = read_csv_rows(OBJECT_DIR / "attribute_codebook.csv")
    actor_attribute_extensions = read_csv_rows(EXT_DIR / "actor_attribute_extensions.csv")
    behavior_concept_extensions = read_csv_rows(EXT_DIR / "behavior_concept_extensions.csv")
    behavior_phrase_extensions = read_csv_rows(EXT_DIR / "behavior_phrase_extensions.csv")
    fit_rules = read_csv_rows(EXT_DIR / "actor_object_fit_rules.csv")
    action_patterns = read_csv_rows(EXT_DIR / "behavior_object_action_patterns.csv")
    slot_policy = read_csv_rows(EXT_DIR / "guide_slot_policy.csv")
    targeting_segments = read_csv_rows(AGENCY_DIR / "targeting_segments.csv")
    model_strategy = read_csv_rows(AGENCY_DIR / "model_strategy_blueprint.csv")
    tri_state = read_csv_rows(AGENCY_DIR / "tri_state_model.csv")
    models = read_csv_rows(OBJECT_DIR / "model_master.csv")
    brands = read_csv_rows(OBJECT_DIR / "brand_master.csv")

    payload = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "generated_by": "scripts/build_agency_strategy_guide_data.py",
            "asset_root": "assets/auto_market_knowledge",
        },
        "actorAttributes": actor_attributes,
        "actorValues": actor_values,
        "behaviorConcepts": behavior_concepts,
        "behaviorPhrases": behavior_phrases,
        "attributeCodebooks": {
            "actor": actor_attribute_codebook,
            "behavior": behavior_attribute_codebook,
            "automobile": automobile_attribute_codebook,
        },
        "extensionSource": {
            "actorAttributeIds": row_ids(actor_attribute_extensions, "attribute_id"),
            "behaviorConceptIds": row_ids(behavior_concept_extensions, "behavior_id"),
            "behaviorPhraseIds": row_ids(behavior_phrase_extensions, "phrase_id"),
        },
        "sourceCounts": {
            "actorAttributes": len(actor_attributes),
            "actorAttributeExtensions": len(actor_attribute_extensions),
            "behaviorConcepts": len(behavior_concepts),
            "behaviorConceptExtensions": len(behavior_concept_extensions),
            "behaviorPhrases": len(behavior_phrases),
            "behaviorPhraseExtensions": len(behavior_phrase_extensions),
            "automobileAttributes": len([row for row in automobile_attribute_codebook if row.get("entity") == "model_master"]),
            "fitRules": len(fit_rules),
            "actionPatterns": len(action_patterns),
            "slotPolicy": len(slot_policy),
            "models": len(models),
        },
        "fitRules": fit_rules,
        "actionPatterns": action_patterns,
        "slotPolicy": slot_policy,
        "targetingSegments": targeting_segments,
        "modelStrategy": model_strategy,
        "triState": tri_state,
        "models": [compact_model(row) for row in models],
        "brands": brands,
        "presets": build_presets(models),
        "featuredAttributeIds": [
            "budget_band",
            "decision_urgency",
            "seating_need",
            "parking_charging_feasibility",
            "brand_origin_preference",
            "dealer_service_priority",
            "current_vehicle_satisfaction",
            "trade_in_readiness",
        ],
        "featuredBehaviorIds": [
            "plans_to_purchase_within_1y",
            "benchmarking",
            "cross_shopping",
            "requested_quote",
            "hot_lead",
            "budget_blocked",
            "charging_blocked",
            "intends_to_switch",
        ],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "window.AGENCY_STRATEGY_GUIDE_DATA = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    print(json.dumps({"wrote": str(OUT.relative_to(ROOT)), "presets": len(payload["presets"])}, indent=2))


if __name__ == "__main__":
    main()
