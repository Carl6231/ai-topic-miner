from __future__ import annotations

import numpy as np
import pandas as pd

from topic_miner.dhs_analysis_data import (
    build_non_infrastructure_asset_score,
    encode_double_gap,
    recode_recent_diarrhoea,
    recode_strict_ari,
)


def test_recode_recent_diarrhoea_uses_only_valid_codes() -> None:
    result = recode_recent_diarrhoea(pd.Series([0, 1, 2, 8, np.nan]))
    assert result.iloc[:3].tolist() == [0, 1, 1]
    assert result.iloc[3:].isna().all()


def test_recode_strict_ari_respects_skip_logic_and_unknowns() -> None:
    frame = pd.DataFrame(
        {
            "h31": [0, 1, 1, 1, 1],
            "h31b": [np.nan, 0, 1, 1, 8],
            "h31c": [np.nan, np.nan, 1, 2, 1],
        }
    )
    result = recode_strict_ari(frame)
    assert result.iloc[:4].tolist() == [0, 0, 1, 0]
    assert np.isnan(result.iloc[4])


def test_asset_score_requires_minimum_items_and_standardizes() -> None:
    frame = pd.DataFrame(
        {
            "v120": [1, 0, 1],
            "v121": [1, 0, np.nan],
            "v122": [0, 0, np.nan],
            "v123": [0, 0, np.nan],
        }
    )
    result = build_non_infrastructure_asset_score(
        frame,
        asset_variables=["v120", "v121", "v122", "v123"],
        minimum_observed_items=3,
    )
    assert result["asset_score"].iloc[:2].tolist() == [0.5, 0.0]
    assert np.isnan(result["asset_score"].iloc[2])
    assert abs(result["asset_score_z"].iloc[:2].mean()) < 1e-12


def test_unknown_infrastructure_is_not_encoded_as_non_double_gap() -> None:
    result = encode_double_gap(
        pd.Series(["adequate", "wash_only_gap", "double_gap", "unknown", np.nan])
    )
    assert result.iloc[:3].tolist() == [0, 0, 1]
    assert result.iloc[3:].isna().all()
