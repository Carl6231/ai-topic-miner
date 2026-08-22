from __future__ import annotations

import numpy as np
import pandas as pd

from topic_miner.causal_policy import (
    EVENT_TIMES,
    MatchResult,
    bootstrap_event_study,
    joint_pretrend_test,
    unit_event_effects,
)


def test_unit_event_effects_recover_known_post_change() -> None:
    rows = []
    for code in ["T", "C1", "C2"]:
        for year in range(1995, 2006):
            value = 0.02 * (year - 1995)
            if code == "T" and year >= 2000:
                value -= 0.1 * (year - 1999)
            rows.append({"country_code": code, "year": year, "outcome": value})
    panel = pd.DataFrame(rows)
    match = MatchResult("T", 2000, ("C1", "C2"), (0.1, 0.2))
    effects = unit_event_effects(panel, "outcome", match).set_index("event_time")
    assert np.isclose(effects.loc[-1, "effect"], 0.0)
    assert np.isclose(effects.loc[0, "effect"], -0.1)
    assert np.isclose(effects.loc[5, "effect"], -0.6)


def test_bootstrap_event_study_and_pretrend_are_finite() -> None:
    rows = []
    for treated in range(12):
        for event_time in EVENT_TIMES:
            rows.append(
                {
                    "treated_code": f"T{treated}",
                    "event_time": event_time,
                    "effect": 0.0 if event_time < 0 else -0.02 * (event_time + 1),
                }
            )
    study, bootstrap = bootstrap_event_study(
        pd.DataFrame(rows), replicates=100, random_state=8
    )
    pretrend = joint_pretrend_test(study, bootstrap)
    assert len(study) == len(EVENT_TIMES)
    assert np.isfinite(study["estimate"]).all()
    assert pretrend["p_value"] == 1.0
