import json

import pandas as pd

from topic_miner.analysis import build_indicator_profile, decoupling_scan, filter_observations_for_analysis, residual_anomaly_scan


def synthetic_obs():
    rows = []
    for c in range(1, 36):
        code = f"C{c:02d}"
        for year in range(2000, 2015):
            x = c * 0.1 + (year - 2000) * 0.05
            y = 2 * x + (0.8 if c <= 5 else 0) + (year - 2000) * 0.01
            pressure = c * 0.2 + (year - 2000) * (0.02 if c > 10 else -0.01)
            welfare = 50 + (year - 2000) * (0.6 if c <= 10 else 0.2)
            rows.extend(
                [
                    {"source": "test", "dataset": "test", "indicator_id": "x", "indicator_name": "Driver", "theme": "economy", "role": "baseline", "direction": "higher_is_better", "unit": "", "country_code": code, "country_name": code, "year": year, "value": x},
                    {"source": "test", "dataset": "test", "indicator_id": "y", "indicator_name": "Outcome", "theme": "health", "role": "welfare", "direction": "higher_is_better", "unit": "", "country_code": code, "country_name": code, "year": year, "value": y},
                    {"source": "test", "dataset": "test", "indicator_id": "p", "indicator_name": "Pressure", "theme": "climate", "role": "pressure", "direction": "lower_is_better", "unit": "", "country_code": code, "country_name": code, "year": year, "value": pressure},
                    {"source": "test", "dataset": "test", "indicator_id": "w", "indicator_name": "Welfare", "theme": "health", "role": "welfare", "direction": "higher_is_better", "unit": "", "country_code": code, "country_name": code, "year": year, "value": welfare},
                ]
            )
    return pd.DataFrame(rows)


def test_profile_has_indicators():
    profile = build_indicator_profile(synthetic_obs())
    assert set(profile["indicator_id"]) == {"x", "y", "p", "w"}
    assert profile["n_countries"].min() == 35


def test_residual_scan_returns_candidates():
    cfg = {"min_pair_obs": 100, "min_pair_countries": 20, "min_country_obs": 5}
    candidates = residual_anomaly_scan(synthetic_obs(), cfg)
    assert not candidates.empty
    assert "residual_anomaly" in set(candidates["candidate_type"])
    assert {"year_min_used", "year_max_used", "n_obs_used", "coverage_warning", "evidence_country_codes"}.issubset(candidates.columns)


def test_decoupling_scan_returns_candidates():
    cfg = {"start_year": 2000, "end_year": 2014}
    candidates = decoupling_scan(synthetic_obs(), cfg)
    assert not candidates.empty
    assert "decoupling" in set(candidates["candidate_type"])
    assert candidates["evidence_year_range"].eq("2000-2014").all()


def test_analysis_filter_removes_aggregates_when_configured():
    obs = synthetic_obs()
    obs["is_real_country"] = True
    obs.loc[obs["country_code"] == "C01", "is_real_country"] = False
    cfg = {"start_year": 2000, "end_year": 2014, "allow_aggregates": False}
    filtered = filter_observations_for_analysis(obs, cfg)
    assert "C01" not in set(filtered["country_code"])
    assert filtered["year"].min() == 2000
    assert filtered["year"].max() == 2014


def test_analysis_filter_can_retain_aggregates_when_countries_only_is_disabled():
    obs = synthetic_obs()
    obs["is_real_country"] = True
    obs.loc[obs["country_code"] == "C01", "is_real_country"] = False
    cfg = {"start_year": 2000, "end_year": 2014, "countries_only": False, "allow_aggregates": False}
    filtered = filter_observations_for_analysis(obs, cfg)
    assert "C01" in set(filtered["country_code"])


def test_decoupling_scan_reports_actual_endpoint_years_when_selected_countries_are_incomplete():
    obs = synthetic_obs()
    obs = obs[
        ~(
            (obs["indicator_id"] == "p")
            & (obs["year"] == 2000)
        )
    ]

    candidates = decoupling_scan(obs, {"start_year": 2000, "end_year": 2014})
    candidate = candidates[
        (candidates["candidate_type"] == "decoupling")
        & (candidates["outcome_indicator"] == "w")
        & (candidates["driver_indicator"] == "p")
    ].iloc[0]

    assert candidate["year_min_used"] == 2000
    assert candidate["evidence_year_range"] == "outcome:2000-2014; driver:2001-2014"
    assert "endpoint_window_varies" in candidate["coverage_warning"]
    endpoint_coverage = json.loads(candidate["evidence_json"])["endpoint_coverage"]
    assert endpoint_coverage["configured_window"] == [2000, 2014]
    assert endpoint_coverage["n_complete_selected_countries"] == 0
