"""Deterministic claim gating for v14 machine-readable evidence states."""

from __future__ import annotations

from typing import Any, Mapping

import numpy as np

from topic_miner.advanced_methods import JOINT_STATE_ORDER


UNSAFE_CLAIM_IDS = (
    "validated_regime_shift",
    "causal_carbon_effect",
    "causal_energy_effect",
    "policy_effect",
    "permanent_country_type",
    "strict_decoupling",
    "mechanistic_inference",
)

BASE_ALLOWED_CLAIM_IDS = (
    "descriptive_time_indexed_state",
    "within_window_certainty_report",
    "temporal_stability_probability_report",
)


def build_claim_gate(
    evidence_category: str,
    simulation_gate: Mapping[str, Any],
) -> dict[str, Any]:
    simulation_status = str(simulation_gate["overall_status"])
    transition_language = "VALIDATED" if simulation_status == "PASS" else "EXPLORATORY"
    allowed = list(BASE_ALLOWED_CLAIM_IDS)
    blocked = list(UNSAFE_CLAIM_IDS)
    reasons = [
        "Ecological descriptive design does not identify causal, mechanistic, policy, or permanent-country effects."
    ]

    if evidence_category == "HIGH_CERTAINTY_LOW_STABILITY":
        ceiling = "CONSERVATIVE_LOW_OVERLAP_FLAG"
        allowed.extend(["between_period_low_overlap", "conservative_transition_screening_flag"])
        phrasing = (
            "High-certainty window-specific states differed with low cross-period evidence-distribution overlap; "
            "this is a conservative screening flag, not a validated regime shift."
        )
    elif evidence_category == "HIGH_CERTAINTY_HIGH_STABILITY":
        ceiling = "DESCRIPTIVE_HIGH_STABILITY"
        allowed.append("between_period_high_overlap")
        phrasing = (
            "High-certainty window-specific states agreed and their evidence distributions had high overlap; "
            "this is descriptive temporal stability, not a permanent country attribute."
        )
    elif evidence_category == "HIGH_CERTAINTY_INTERMEDIATE_STABILITY":
        ceiling = "DESCRIPTIVE_INTERMEDIATE_STABILITY"
        allowed.append("between_period_intermediate_overlap")
        phrasing = (
            "High-certainty window-specific evidence had intermediate cross-period overlap; "
            "report the continuous probability without forcing a stable or transition label."
        )
    elif evidence_category == "WITHIN_WINDOW_UNCERTAIN":
        ceiling = "WITHIN_WINDOW_UNCERTAIN"
        allowed.append("within_window_uncertainty_report")
        phrasing = (
            "At least one window did not meet the high-certainty rule; report probabilities and uncertainty "
            "without a categorical temporal claim."
        )
    else:
        raise ValueError(f"Unknown evidence category: {evidence_category}")

    if simulation_status != "PASS":
        reasons.append(
            "The genuine-regime-shift confident-transition sensitivity gate failed; transition labels remain exploratory."
        )
        if "validated_regime_shift" not in blocked:
            blocked.append("validated_regime_shift")
    elif evidence_category == "HIGH_CERTAINTY_LOW_STABILITY":
        allowed.append("validated_regime_shift")
        blocked.remove("validated_regime_shift")

    return {
        "claim_ceiling": ceiling,
        "simulation_performance_status": simulation_status,
        "transition_language": transition_language,
        "allowed_claim_ids": sorted(set(allowed)),
        "blocked_claim_ids": sorted(set(blocked)),
        "required_phrasing": phrasing,
        "downgrade_reasons": reasons,
    }


def evaluate_claim(record: Mapping[str, Any], claim_id: str) -> str:
    gate = record["claim_gate"]
    if claim_id in gate["blocked_claim_ids"]:
        return "BLOCK"
    if claim_id in gate["allowed_claim_ids"]:
        return "ALLOW"
    return "BLOCK_UNDECLARED"


def internal_consistency_errors(record: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    for window_name in ["full", "early", "late"]:
        window = record["windows"][window_name]
        membership = window["membership"]
        probabilities = membership["joint_state_probabilities"]
        if set(probabilities) != set(JOINT_STATE_ORDER):
            errors.append(f"{window_name}: state probability keys")
            continue
        if not np.isclose(sum(probabilities.values()), 1.0):
            errors.append(f"{window_name}: probability closure")
        deterministic = window["deterministic_joint_state"]
        if not np.isclose(
            membership["assigned_state_probability"], probabilities[deterministic]
        ):
            errors.append(f"{window_name}: assigned probability")
        modal = max(JOINT_STATE_ORDER, key=lambda state: probabilities[state])
        if membership["modal_state"] != modal:
            errors.append(f"{window_name}: modal state")
        if not np.isclose(membership["modal_state_probability"], probabilities[modal]):
            errors.append(f"{window_name}: modal probability")
        modal_agreement = modal == deterministic
        if membership["modal_state_agreement"] != modal_agreement:
            errors.append(f"{window_name}: modal agreement")
        high_certainty = (
            membership["assigned_state_probability"] >= 0.8 and modal_agreement
        )
        if membership["high_certainty"] != high_certainty:
            errors.append(f"{window_name}: high-certainty rule")

    early_window = record["windows"]["early"]
    late_window = record["windows"]["late"]
    early = early_window["membership"]["joint_state_probabilities"]
    late = late_window["membership"]["joint_state_probabilities"]
    expected_stability = sum(early[state] * late[state] for state in JOINT_STATE_ORDER)
    temporal = record["temporal_stability"]
    if not np.isclose(
        temporal["temporal_stability_probability"], expected_stability
    ):
        errors.append("temporal stability probability")
    hard_stable = (
        early_window["deterministic_joint_state"]
        == late_window["deterministic_joint_state"]
    )
    if temporal["hard_state_stable"] != hard_stable:
        errors.append("hard state stability")
    if temporal["early_state"] != early_window["deterministic_joint_state"]:
        errors.append("early state linkage")
    if temporal["late_state"] != late_window["deterministic_joint_state"]:
        errors.append("late state linkage")

    expected_gate = build_claim_gate(
        temporal["evidence_category"],
        {"overall_status": record["claim_gate"]["simulation_performance_status"]},
    )
    if record["claim_gate"] != expected_gate:
        errors.append("claim gate reconstruction")
    return errors


__all__ = [
    "BASE_ALLOWED_CLAIM_IDS",
    "UNSAFE_CLAIM_IDS",
    "build_claim_gate",
    "evaluate_claim",
    "internal_consistency_errors",
]
