import numpy as np
import pandas as pd

from topic_miner.infectious_advanced import (
    add_service_composites,
    classify_sequence,
    detect_takeoff_year,
    label_stability_consensus,
    temporal_replication_status,
)
from topic_miner.infectious_advanced_pipeline import _ipw_signal_sensitivity, _write_frame


def test_service_composites_require_both_components():
    panel = pd.DataFrame(
        {
            "water": [80.0, 80.0, np.nan],
            "sanitation": [20.0, np.nan, 30.0],
            "cooking": [40.0, 40.0, 40.0],
            "electricity": [90.0, np.nan, 60.0],
        }
    )
    arithmetic = add_service_composites(
        panel, ["water", "sanitation"], ["cooking", "electricity"], "arithmetic"
    )
    geometric = add_service_composites(
        panel, ["water", "sanitation"], ["cooking", "electricity"], "geometric"
    )
    bottleneck = add_service_composites(
        panel, ["water", "sanitation"], ["cooking", "electricity"], "bottleneck"
    )
    assert arithmetic.loc[0, "wash_access_spec"] == 50.0
    assert np.isclose(geometric.loc[0, "wash_access_spec"], 40.0)
    assert bottleneck.loc[0, "wash_access_spec"] == 20.0
    assert np.isnan(arithmetic.loc[1, "wash_access_spec"])
    assert np.isnan(arithmetic.loc[1, "household_energy_access_spec"])


def test_takeoff_requires_sustained_gain_and_classifies_order():
    years = np.arange(2000, 2011)
    sustained = pd.Series([20, 20, 21, 22, 30, 34, 35, 36, 37, 38, 39], index=years)
    transient = pd.Series([20, 20, 21, 22, 35, 21, 21, 22, 22, 22, 22], index=years)
    assert detect_takeoff_year(sustained, gain_threshold=10, rolling_years=5) == 2004
    assert detect_takeoff_year(transient, gain_threshold=10, rolling_years=5) is None
    assert classify_sequence(2004, 2009, 20, 20, synchrony_years=3) == "WASH_FIRST"
    assert classify_sequence(2007, 2009, 20, 20, synchrony_years=3) == "SYNCHRONOUS"
    assert classify_sequence(None, 2009, 20, 20, synchrony_years=3) == "ENERGY_ONLY"
    assert classify_sequence(None, None, 95, 94, synchrony_years=3) == "ALREADY_HIGH_BOTH"


def test_stability_consensus_does_not_call_fragile_label_stable():
    specs = pd.DataFrame(
        {
            "country_code": ["AAA"] * 8 + ["BBB"] * 8,
            "cause_code": [110] * 16,
            "label": ["double_gap_high_burden"] * 8 + ["mortality_lag_mismatch"] * 4 + ["mixed"] * 4,
            "threshold": [0.25, 0.5, 0.5, 0.5, 0.5, 1.0, 1.0, 1.0] * 2,
            "is_primary_spec": [False, True, False, False, False, False, False, False] * 2,
        }
    )
    out = label_stability_consensus(
        specs, structural_support_min=0.75, strict_support_min=0.80, primary_threshold=0.5
    ).set_index("country_code")
    assert bool(out.loc["AAA", "stable_core"])
    assert not bool(out.loc["BBB", "stable_core"])
    assert out.loc["BBB", "stability_status"] == "MEASUREMENT_OR_THRESHOLD_SENSITIVE"


def test_temporal_replication_status_is_explicit():
    assert temporal_replication_status("double_gap_high_burden", "double_gap_high_burden") == "PERSISTENT"
    assert temporal_replication_status("double_gap_high_burden", "mixed") == "RESOLVED_OR_NOT_REPLICATED"
    assert temporal_replication_status("mixed", "double_gap_high_burden") == "EMERGENT_IN_VALIDATION"
    assert temporal_replication_status("mortality_lag_mismatch", "service_gain_lag_mismatch") == "CHANGED_TYPE"
    assert temporal_replication_status("synchronized_progress", "synchronized_progress") == "NO_MISMATCH_IN_EITHER_PERIOD"


def test_ipw_sensitivity_suppresses_weighted_result_when_overlap_blocked():
    primary = pd.DataFrame(
        {
            "country_code": ["AAA", "BBB"],
            "cause_code": [110, 110],
            "screen_eligible": [True, True],
            "label": ["double_gap_high_burden", "mixed_or_no_clear_signal"],
        }
    )
    propensity = pd.DataFrame(
        {
            "country_code": ["AAA", "BBB"],
            "cause_code": [110, 110],
            "included": [1, 1],
            "ipw": [50.0, 1.0],
            "ipw_status": ["BLOCKED_IPW_POOR_OVERLAP"] * 2,
        }
    )
    result = _ipw_signal_sensitivity(primary, propensity)
    assert result["ipw_weighted_fraction"].isna().all()


def test_output_period_is_driven_by_requested_window(tmp_path):
    path = tmp_path / "audit.csv"
    _write_frame(path, pd.DataFrame({"value": [1]}), 2003, 2019)
    observed = pd.read_csv(path)
    assert observed.loc[0, "requested_start_year"] == 2003
    assert observed.loc[0, "requested_end_year"] == 2019
