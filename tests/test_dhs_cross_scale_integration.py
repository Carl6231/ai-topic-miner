from __future__ import annotations

import numpy as np
import pandas as pd

from topic_miner.dhs_cross_scale_integration import (
    directional_alignment,
    unadjusted_assignment_bound,
    weighted_mean,
)


def test_weighted_mean_ignores_missing_and_nonpositive_weights() -> None:
    values = pd.Series([0.0, 1.0, 1.0, np.nan])
    weights = pd.Series([1.0, 3.0, 0.0, 2.0])
    assert weighted_mean(values, weights) == 0.75


def test_directional_alignment_preserves_mismatch() -> None:
    assert directional_alignment(-0.1, -2.0) == "aligned"
    assert directional_alignment(-0.1, 2.0) == "mismatched"
    assert directional_alignment(0.0, -2.0) == "flat_or_mixed"
    assert directional_alignment(np.nan, -2.0) == "not_assessable"


def test_unknown_assignment_bound_keeps_outcomes_observed() -> None:
    survey = pd.DataFrame(
        {
            "recent_diarrhoea": [0, 1, 1, 0],
            "survey_weight": [1.0, 1.0, 1.0, 1.0],
            "infrastructure_state_strict": [
                "adequate",
                "double_gap",
                "unknown",
                "unknown",
            ],
            "double_gap_strict": [0.0, 1.0, np.nan, np.nan],
        }
    )
    to_non_double = unadjusted_assignment_bound(survey, 0)
    to_double = unadjusted_assignment_bound(survey, 1)
    assert to_non_double["unknown_count"] == 2
    assert to_non_double["assigned_non_double_count"] == 3
    assert to_double["assigned_double_count"] == 3
