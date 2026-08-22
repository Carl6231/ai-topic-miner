import numpy as np
import pytest

from topic_miner.advanced_methods import JOINT_STATE_ORDER
from topic_miner.certainty_stability import (
    WindowMembership,
    bootstrap_window_membership,
    classify_fractional_change,
    empirical_claim_level,
    evidence_category,
    minimum_segment_size,
    state_match_probability,
    wilson_interval,
)


def membership(state, probability=0.9):
    remainder = (1 - probability) / (len(JOINT_STATE_ORDER) - 1)
    probabilities = {label: remainder for label in JOINT_STATE_ORDER}
    probabilities[state] = probability
    return WindowMembership(
        deterministic_state=state,
        assigned_probability=probability,
        modal_state=state,
        modal_probability=probability,
        normalized_entropy=0.1,
        probabilities=probabilities,
        replicates=1000,
        block_length=4,
    )


def test_fractional_state_has_symmetric_percentage_boundaries():
    assert classify_fractional_change(-0.05) == "stable"
    assert classify_fractional_change(0.05) == "stable"
    assert classify_fractional_change(-0.050001) == "decline"
    assert classify_fractional_change(0.050001) == "rise"


def test_minimum_segment_rule_scales_with_window():
    assert minimum_segment_size(17) == 5
    assert minimum_segment_size(34) == 8
    with pytest.raises(ValueError):
        minimum_segment_size(9)


def test_state_match_probability_is_distribution_overlap():
    state = JOINT_STATE_ORDER[0]
    other = JOINT_STATE_ORDER[-1]
    same = {label: float(label == state) for label in JOINT_STATE_ORDER}
    different = {label: float(label == other) for label in JOINT_STATE_ORDER}
    assert state_match_probability(same, same) == 1.0
    assert state_match_probability(same, different) == 0.0


def test_evidence_categories_separate_certainty_and_stability():
    early = membership(JOINT_STATE_ORDER[0])
    late_same = membership(JOINT_STATE_ORDER[0])
    late_different = membership(JOINT_STATE_ORDER[-1])
    assert evidence_category(early, late_same, 0.82) == "HIGH_CERTAINTY_HIGH_STABILITY"
    assert evidence_category(early, late_different, 0.05) == "HIGH_CERTAINTY_LOW_STABILITY"
    uncertain = membership(JOINT_STATE_ORDER[-1], 0.6)
    assert evidence_category(early, uncertain, 0.3) == "WITHIN_WINDOW_UNCERTAIN"


def test_bootstrap_membership_is_reproducible_and_normalized():
    years = np.arange(1990, 2007)
    carbon = np.exp(np.linspace(1.0, 1.4, len(years)))
    energy = np.exp(np.linspace(2.0, 1.6, len(years)))
    first = bootstrap_window_membership(years, carbon, energy, replicates=50, random_state=4)[2]
    second = bootstrap_window_membership(years, carbon, energy, replicates=50, random_state=4)[2]
    assert first.probabilities == second.probabilities
    assert sum(first.probabilities.values()) == pytest.approx(1.0)
    assert first.deterministic_state == "CO2 rise | energy decline"


def test_wilson_and_claim_rules():
    low, high = wilson_interval(5, 10)
    assert low < 0.5 < high
    assert empirical_claim_level(0, 100) == "METHOD_ONLY"
    assert empirical_claim_level(2, 100) == "DOCUMENTED_EXCEPTIONS"
    assert empirical_claim_level(5, 100) == "REPRODUCIBLE_SUBGROUP"
