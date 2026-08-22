from __future__ import annotations

import pandas as pd

from topic_miner.dhs_cross_scale import build_exposure_state, classify_label


def test_classify_label_respects_unimproved_before_improved() -> None:
    specification = {
        "order": ["exclude", "unimproved", "improved", "ambiguous"],
        "exclude": ["other"],
        "unimproved": ["unprotected well"],
        "improved": ["protected well"],
        "ambiguous": [],
    }
    assert classify_label("Unprotected well", specification) == "unimproved"
    assert classify_label("Protected well", specification) == "improved"
    assert classify_label("Generic well", specification) == "ambiguous"


def test_strict_water_classification_leaves_delivered_water_ambiguous() -> None:
    specification = {
        "order": ["exclude", "unimproved", "improved", "ambiguous"],
        "exclude": ["not de jure", "not a de", "other"],
        "unimproved": ["surface water"],
        "improved": ["piped", "protected spring"],
        "ambiguous": [],
        "broad_improved": ["bottled water", "tanker truck"],
    }
    assert classify_label("Bottled water", specification) == "ambiguous"
    assert classify_label("Tanker truck", specification) == "ambiguous"
    assert classify_label("Not a de jure resident", specification) == "exclude"


def test_build_exposure_state_constructs_four_state_typology() -> None:
    frame = pd.DataFrame(
        {
            "v115": [996, 10, 10, 60],
            "v160": [0, 1, 0, 0],
            "v119": [1, 1, 0, 0],
        }
    )
    exposure = build_exposure_state(
        frame,
        water_category=pd.Series(
            ["improved", "improved", "improved", "improved"]
        ),
        sanitation_category=pd.Series(
            ["improved", "improved", "improved", "improved"]
        ),
        fuel_category=pd.Series(["clean", "clean", "polluting", "polluting"]),
        water_time_max=30,
        water_on_premises_code=996,
    )
    assert exposure["infrastructure_state"].tolist() == [
        "adequate",
        "wash_only_gap",
        "energy_only_gap",
        "double_gap",
    ]
