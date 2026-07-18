import math

import pandas as pd

import topic_miner.infectious_pipeline as infectious_pipeline
from topic_miner.infectious_screen import (
    build_country_year_panel,
    build_mismatch_candidates,
    summarize_trajectories,
    threshold_sensitivity,
)


def _config():
    return {
        "analysis": {
            "start_year": 2000,
            "end_year": 2021,
            "start_window": [2000, 2004],
            "end_window": [2017, 2021],
            "min_years_per_core_metric": 10,
            "min_endpoint_span_years": 15,
            "robust_z_threshold": 0.5,
        },
        "who_ghe": {"causes": [{"code": 110, "slug": "diarrhoeal_diseases"}]},
        "worldbank": {
            "indicators": [
                {"id": "water", "key": "safely_managed_drinking_water"},
                {"id": "sanitation", "key": "safely_managed_sanitation"},
                {"id": "cooking", "key": "clean_cooking_access"},
                {"id": "electricity", "key": "electricity_access"},
            ]
        },
        "indicator_groups": {
            "wash_access": ["safely_managed_drinking_water", "safely_managed_sanitation"],
            "household_energy_access": ["clean_cooking_access", "electricity_access"],
        },
    }


def test_country_year_panel_requires_both_composite_components():
    outcomes = pd.DataFrame(
        [
            {
                "country_code": "AAA",
                "year": 2021,
                "cause_code": 110,
                "cause_name": "Diarrhoeal diseases",
                "complete_under5_age_coverage": True,
                "under5_death_rate_per_100k": 100,
            }
        ]
    )
    wdi = pd.DataFrame(
        [
            {"indicator_id": "water", "country_code": "AAA", "country_name": "A", "year": 2021, "value": 80},
            {"indicator_id": "cooking", "country_code": "AAA", "country_name": "A", "year": 2021, "value": 60},
            {"indicator_id": "electricity", "country_code": "AAA", "country_name": "A", "year": 2021, "value": 100},
        ]
    )

    panel = build_country_year_panel(outcomes, wdi, _config()).iloc[0]

    assert pd.isna(panel["wash_access"])
    assert panel["household_energy_access"] == 80


def test_trajectory_screen_surfaces_prespecified_mismatch_types():
    rows = []
    for country_index in range(30):
        code = f"C{country_index:02d}"
        mortality_rate = 0.02 + country_index * 0.0008
        mortality_start = 900 + country_index * 5
        wash_start = 35 + country_index * 0.4
        energy_start = 30 + country_index * 0.5
        wash_gain = 0.8 + country_index * 0.01
        energy_gain = 0.9 + country_index * 0.01
        if code == "C00":
            mortality_rate, wash_gain, energy_gain = 0.001, 3.0, 3.0
        elif code == "C01":
            mortality_rate, wash_gain, energy_gain = 0.12, 0.05, 0.05
        elif code == "C02":
            mortality_start, mortality_rate = 4000, 0.0
            wash_start, energy_start, wash_gain, energy_gain = 2, 2, 0.02, 0.02
        for year in range(2000, 2022):
            elapsed = year - 2000
            rows.append(
                {
                    "country_code": code,
                    "country_name": code,
                    "cause_code": 110,
                    "cause_name": "Diarrhoeal diseases",
                    "cause_slug": "diarrhoeal_diseases",
                    "year": year,
                    "under5_death_rate_per_100k": mortality_start * math.exp(-mortality_rate * elapsed),
                    "wash_access": min(100, wash_start + wash_gain * elapsed),
                    "household_energy_access": min(100, energy_start + energy_gain * elapsed),
                }
            )

    summary = summarize_trajectories(pd.DataFrame(rows), _config())
    labels = summary.set_index("country_code")["screen_label"]

    assert labels["C00"] == "mortality_lag_mismatch"
    assert labels["C01"] == "service_gain_lag_mismatch"
    assert labels["C02"] == "double_gap_high_burden"
    assert summary["screen_eligible"].all()
    assert summary["requested_start_year"].eq(2000).all()
    assert summary["requested_end_year"].eq(2021).all()
    candidates = build_mismatch_candidates(summary)
    assert {"C00", "C01", "C02"}.issubset(set(candidates["country_code"]))
    sensitivity = threshold_sensitivity(summary, [0.5, 1.0])
    assert set(sensitivity["robust_z_threshold"]) == {0.5, 1.0}


def test_country_year_panel_does_not_screen_disabled_optional_malaria():
    config = _config()
    config["who_ghe"]["causes"].append(
        {"code": 220, "slug": "malaria", "screen_enabled": False}
    )
    outcomes = pd.DataFrame(
        [
            {
                "country_code": "AAA",
                "year": 2021,
                "cause_code": code,
                "cause_name": name,
                "complete_under5_age_coverage": True,
                "under5_death_rate_per_100k": 100,
            }
            for code, name in [(110, "Diarrhoeal diseases"), (220, "Malaria")]
        ]
    )
    wdi = pd.DataFrame(
        [
            {
                "indicator_id": indicator,
                "country_code": "AAA",
                "country_name": "A",
                "year": 2021,
                "value": 80,
            }
            for indicator in ["water", "sanitation", "cooking", "electricity"]
        ]
    )

    panel = build_country_year_panel(outcomes, wdi, config)

    assert set(panel["cause_code"]) == {110}


def test_report_absolute_burden_uses_full_outcome_universe(tmp_path, monkeypatch):
    monkeypatch.setattr(infectious_pipeline, "REPORT_DIR", tmp_path)
    summary = pd.DataFrame(
        [
            {
                "country_code": "AAA",
                "country_name": "Eligible Low",
                "cause_name": "Diarrhoeal diseases",
                "screen_eligible": True,
                "under5_deaths_end": 100,
                "under5_death_rate_per_100k_end": 10,
                **{signal: False for signal in infectious_pipeline.SCREEN_SIGNALS},
            },
            {
                "country_code": "BBB",
                "country_name": "Excluded High",
                "cause_name": "Diarrhoeal diseases",
                "screen_eligible": False,
                "under5_deaths_end": 1000,
                "under5_death_rate_per_100k_end": 100,
                **{signal: False for signal in infectious_pipeline.SCREEN_SIGNALS},
            },
        ]
    )
    config = _config()
    config["study"] = {"title": "test"}
    config["analysis"].update(
        {
            "min_eligible_countries_per_required_cause": 1,
            "robust_z_clip": 5.0,
        }
    )
    manifest = {
        "status": "PASS_DESCRIPTIVE_SCREEN",
        "public_redistribution_status": "BLOCKER_GHE_REDISTRIBUTION_LICENSE",
        "outputs": [],
        "source_status": [],
    }

    infectious_pipeline._write_report(config, manifest, summary, pd.DataFrame())

    report = (tmp_path / "RUN_REPORT.md").read_text(encoding="utf-8")
    assert "Excluded High (BBB)" in report
