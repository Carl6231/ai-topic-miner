import argparse
import json

import pandas as pd
import pytest

from topic_miner import cli
from topic_miner.sources.owid import OwidError, fetch_owid
from topic_miner.sources.worldbank import WorldBankError


def test_non_strict_owid_failure_records_blocked_status(tmp_path, monkeypatch):
    def fail_download(url: str, timeout: int = 30) -> str:
        raise OwidError(f"OWID request failed 503: {url}")

    monkeypatch.setattr("topic_miner.sources.owid._download_text", fail_download)
    statuses: list[dict] = []

    result = fetch_owid(
        [{"slug": "example-chart"}],
        raw_dir=tmp_path,
        strict=False,
        statuses=statuses,
    )

    assert result.empty
    assert statuses == [
        {
            "source": "owid",
            "chart": "example-chart",
            "status": "blocked_by_network",
            "observation_count": 0,
            "detail": "OWID request failed 503: https://ourworldindata.org/grapher/example-chart.csv",
        }
    ]


def test_non_strict_owid_parse_failure_records_parse_status(tmp_path, monkeypatch):
    (tmp_path / "example-chart.csv").write_text("not,a,usable,csv", encoding="utf-8")
    (tmp_path / "example-chart.metadata.json").write_text("{}", encoding="utf-8")

    def fail_parse(*args, **kwargs):
        raise pd.errors.ParserError("malformed CSV")

    monkeypatch.setattr("topic_miner.sources.owid.pd.read_csv", fail_parse)
    statuses: list[dict] = []

    result = fetch_owid(
        [{"slug": "example-chart"}],
        raw_dir=tmp_path,
        strict=False,
        statuses=statuses,
    )

    assert result.empty
    assert statuses[0]["status"] == "parse_failed"
    assert statuses[0]["detail"] == "malformed CSV"


def test_fetch_writes_degraded_source_status_when_other_source_succeeds(tmp_path, monkeypatch):
    config_path = tmp_path / "indicators.yml"
    config_path.write_text(
        """
analysis:
  allow_aggregates: false
worldbank:
  enabled: true
  indicators:
    - id: TEST.INDICATOR
owid:
  enabled: true
  strict: false
  charts:
    - slug: example-chart
""",
        encoding="utf-8",
    )
    worldbank_frame = pd.DataFrame(
        [
            {
                "source": "worldbank",
                "dataset": "test",
                "indicator_id": "TEST.INDICATOR",
                "indicator_name": "Test indicator",
                "theme": "test",
                "role": "baseline",
                "direction": "neutral",
                "unit": "",
                "country_code": "USA",
                "country_name": "United States",
                "year": 2020,
                "value": 1.0,
            }
        ]
    )

    def fake_fetch_owid(specs, raw_dir, strict=False, statuses=None):
        statuses.append(
            {
                "source": "owid",
                "chart": "example-chart",
                "status": "blocked_by_network",
                "observation_count": 0,
                "detail": "OWID request failed 503",
            }
        )
        return pd.DataFrame()

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "fetch_worldbank", lambda *args, **kwargs: worldbank_frame)
    monkeypatch.setattr(cli, "fetch_owid", fake_fetch_owid)
    monkeypatch.setattr(
        cli,
        "build_country_metadata",
        lambda observations: pd.DataFrame({"country_code": ["USA"], "is_real_country": [True]}),
    )

    cli.cmd_fetch(argparse.Namespace(config=str(config_path)))

    status = json.loads((tmp_path / "reports/fetch_status.json").read_text(encoding="utf-8"))
    assert status["degraded"] is True
    assert status["sources"][0] == {
        "source": "worldbank",
        "status": "success",
        "requested_indicators": 1,
        "observation_count": 1,
        "detail": "",
    }
    assert status["sources"][1]["status"] == "blocked_by_network"
    assert (tmp_path / "data/processed/observations.csv").exists()


def test_fetch_writes_status_before_strict_owid_failure(tmp_path, monkeypatch):
    config_path = tmp_path / "indicators.yml"
    config_path.write_text(
        """
worldbank:
  enabled: true
  indicators:
    - id: TEST.INDICATOR
owid:
  enabled: true
  strict: true
  charts:
    - slug: example-chart
""",
        encoding="utf-8",
    )
    worldbank_frame = pd.DataFrame(
        [
            {
                "source": "worldbank",
                "dataset": "test",
                "indicator_id": "TEST.INDICATOR",
                "indicator_name": "Test indicator",
                "theme": "test",
                "role": "baseline",
                "direction": "neutral",
                "unit": "",
                "country_code": "USA",
                "country_name": "United States",
                "year": 2020,
                "value": 1.0,
            }
        ]
    )

    def fail_fetch_owid(specs, raw_dir, strict=False, statuses=None):
        statuses.append(
            {
                "source": "owid",
                "chart": "example-chart",
                "status": "blocked_by_network",
                "observation_count": 0,
                "detail": "OWID request failed 503",
            }
        )
        raise OwidError("OWID request failed 503")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "fetch_worldbank", lambda *args, **kwargs: worldbank_frame)
    monkeypatch.setattr(cli, "fetch_owid", fail_fetch_owid)

    with pytest.raises(OwidError):
        cli.cmd_fetch(argparse.Namespace(config=str(config_path)))

    status = json.loads((tmp_path / "reports/fetch_status.json").read_text(encoding="utf-8"))
    assert status["degraded"] is True
    assert [row["status"] for row in status["sources"]] == ["success", "blocked_by_network"]


def test_fetch_writes_status_before_worldbank_failure(tmp_path, monkeypatch):
    config_path = tmp_path / "indicators.yml"
    config_path.write_text(
        """
worldbank:
  enabled: true
  indicators:
    - id: TEST.INDICATOR
owid:
  enabled: false
""",
        encoding="utf-8",
    )

    def fail_fetch_worldbank(*args, **kwargs):
        raise WorldBankError("World Bank request failed: test outage")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "fetch_worldbank", fail_fetch_worldbank)

    with pytest.raises(WorldBankError):
        cli.cmd_fetch(argparse.Namespace(config=str(config_path)))

    status = json.loads((tmp_path / "reports/fetch_status.json").read_text(encoding="utf-8"))
    assert status == {
        "degraded": True,
        "sources": [
            {
                "source": "worldbank",
                "status": "blocked_by_network",
                "requested_indicators": 1,
                "observation_count": 0,
                "detail": "World Bank request failed: test outage",
            }
        ],
    }
