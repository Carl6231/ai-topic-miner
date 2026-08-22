from topic_miner.evidence_state import build_claim_gate


def test_failed_simulation_forces_exploratory_low_overlap_gate():
    gate = build_claim_gate(
        "HIGH_CERTAINTY_LOW_STABILITY", {"overall_status": "FAIL"}
    )
    assert gate["claim_ceiling"] == "CONSERVATIVE_LOW_OVERLAP_FLAG"
    assert gate["transition_language"] == "EXPLORATORY"
    assert "validated_regime_shift" in gate["blocked_claim_ids"]
    assert "conservative_transition_screening_flag" in gate["allowed_claim_ids"]


def test_uncertain_window_has_no_transition_claim():
    gate = build_claim_gate(
        "WITHIN_WINDOW_UNCERTAIN", {"overall_status": "FAIL"}
    )
    assert gate["claim_ceiling"] == "WITHIN_WINDOW_UNCERTAIN"
    assert "conservative_transition_screening_flag" not in gate["allowed_claim_ids"]


def test_successful_simulation_would_not_override_ecological_boundaries():
    gate = build_claim_gate(
        "HIGH_CERTAINTY_LOW_STABILITY", {"overall_status": "PASS"}
    )
    assert "validated_regime_shift" in gate["allowed_claim_ids"]
    assert "causal_carbon_effect" in gate["blocked_claim_ids"]
    assert "permanent_country_type" in gate["blocked_claim_ids"]
