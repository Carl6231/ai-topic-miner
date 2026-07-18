import pandas as pd
import pytest

from topic_miner.sources.who_ghe import (
    WhoGheClient,
    WhoGheError,
    fetch_under5_outcomes,
    normalize_under5_outcomes,
)


def test_normalize_under5_outcomes_sums_age_groups_and_recomputes_rate():
    raw = pd.DataFrame(
        [
            {
                "DIM_COUNTRY_CODE": "AAA",
                "DIM_YEAR_CODE": 2021,
                "DIM_AGEGROUP_CODE": "Y0T1",
                "DIM_SEX_CODE": "TOTAL",
                "DIM_GHECAUSE_CODE": 110,
                "DIM_GHECAUSE_TITLE": "Diarrhoeal diseases",
                "ATTR_POPULATION_NUMERIC": 1000,
                "VAL_DTHS_COUNT_NUMERIC": 10,
                "VAL_DTHS_COUNT_LOW": 8,
                "VAL_DTHS_COUNT_HIGH": 12,
            },
            {
                "DIM_COUNTRY_CODE": "AAA",
                "DIM_YEAR_CODE": 2021,
                "DIM_AGEGROUP_CODE": "Y1T4",
                "DIM_SEX_CODE": "TOTAL",
                "DIM_GHECAUSE_CODE": 110,
                "DIM_GHECAUSE_TITLE": "Diarrhoeal diseases",
                "ATTR_POPULATION_NUMERIC": 4000,
                "VAL_DTHS_COUNT_NUMERIC": 15,
                "VAL_DTHS_COUNT_LOW": 12,
                "VAL_DTHS_COUNT_HIGH": 18,
            },
        ]
    )

    outcome = normalize_under5_outcomes(raw).iloc[0]

    assert outcome["under5_population"] == 5000
    assert outcome["under5_deaths"] == 25
    assert outcome["under5_death_rate_per_100k"] == 500
    assert bool(outcome["complete_under5_age_coverage"]) is True


def test_normalize_under5_outcomes_marks_incomplete_age_coverage():
    raw = pd.DataFrame(
        [
            {
                "DIM_COUNTRY_CODE": "AAA",
                "DIM_YEAR_CODE": 2021,
                "DIM_AGEGROUP_CODE": "Y0T1",
                "DIM_SEX_CODE": "TOTAL",
                "DIM_GHECAUSE_CODE": 390,
                "DIM_GHECAUSE_TITLE": "Lower respiratory infections",
                "ATTR_POPULATION_NUMERIC": 1000,
                "VAL_DTHS_COUNT_NUMERIC": 10,
                "VAL_DTHS_COUNT_LOW": 8,
                "VAL_DTHS_COUNT_HIGH": 12,
            }
        ]
    )

    outcome = normalize_under5_outcomes(raw).iloc[0]

    assert bool(outcome["complete_under5_age_coverage"]) is False


def test_who_ghe_pagination_follows_next_link(monkeypatch):
    client = WhoGheClient()
    calls = []

    def fake_get(url_or_path, params=None):
        calls.append((url_or_path, params))
        if len(calls) == 1:
            return {"value": [{"row": 1}], "@odata.nextLink": "https://example.test/page2"}
        return {"value": [{"row": 2}]}

    monkeypatch.setattr(client, "get", fake_get)

    rows = client._fetch_paginated("/test", {"$top": 1})

    assert rows == [{"row": 1}, {"row": 2}]
    assert calls == [("/test", {"$top": 1}), ("https://example.test/page2", None)]


def test_incomplete_annual_core_is_a_blocker(tmp_path, monkeypatch):
    incomplete = pd.DataFrame(
        [
            {
                "DIM_COUNTRY_CODE": "AAA",
                "DIM_YEAR_CODE": 2021,
                "DIM_AGEGROUP_CODE": "Y0T1",
                "DIM_SEX_CODE": "TOTAL",
                "DIM_GHECAUSE_CODE": 110,
                "DIM_GHECAUSE_TITLE": "Diarrhoeal diseases",
                "ATTR_POPULATION_NUMERIC": 1000,
                "VAL_DTHS_COUNT_NUMERIC": 10,
            }
        ]
    )
    incomplete.attrs["acquisition_status"] = "success"
    monkeypatch.setattr(WhoGheClient, "fetch_cause", lambda *args, **kwargs: incomplete)
    statuses = []

    with pytest.raises(WhoGheError, match="annual core is incomplete"):
        fetch_under5_outcomes(
            [{"code": 110, "required": True}],
            raw_dir=tmp_path,
            start_year=2021,
            end_year=2021,
            expected_country_count=1,
            statuses=statuses,
        )

    assert statuses[0]["status"] == "blocked_by_source_or_network"


def test_optional_cause_failure_does_not_block_required_outcome(tmp_path, monkeypatch):
    required = pd.DataFrame(
        [
            {
                "DIM_COUNTRY_CODE": "AAA",
                "DIM_YEAR_CODE": 2021,
                "DIM_AGEGROUP_CODE": age_code,
                "DIM_SEX_CODE": "TOTAL",
                "DIM_GHECAUSE_CODE": 110,
                "DIM_GHECAUSE_TITLE": "Diarrhoeal diseases",
                "ATTR_POPULATION_NUMERIC": 1000,
                "VAL_DTHS_COUNT_NUMERIC": 10,
            }
            for age_code in ["Y0T1", "Y1T4"]
        ]
    )
    required.attrs["acquisition_status"] = "success"

    def fake_fetch(_client, cause_code, **_kwargs):
        if cause_code == 220:
            raise WhoGheError("optional source unavailable")
        return required

    monkeypatch.setattr(WhoGheClient, "fetch_cause", fake_fetch)
    statuses = []

    outcomes = fetch_under5_outcomes(
        [
            {"code": 110, "required": True},
            {"code": 220, "required": False},
        ],
        raw_dir=tmp_path,
        start_year=2021,
        end_year=2021,
        expected_country_count=1,
        statuses=statuses,
    )

    assert set(outcomes["cause_code"]) == {110}
    assert statuses[-1]["cause_code"] == 220
    assert statuses[-1]["status"] == "blocked_by_source_or_network"
