from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from topic_miner.infectious_screen import SCREEN_SIGNALS


CONFIG_PATH = Path("config/infectious_child_mortality.yml")
OUTCOMES_PATH = Path("data/processed/infectious_screen/who_ghe_under5_outcomes.csv")
SUMMARY_PATH = Path("reports/infectious_screen/trajectory_summary.csv")
CANDIDATES_PATH = Path("reports/infectious_screen/mismatch_candidates.csv")
MANIFEST_PATH = Path("reports/infectious_screen/run_manifest.json")
RECONCILIATION_PATH = Path("reports/infectious_screen/xlsx_anchor_reconciliation.json")


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    outcomes = pd.read_csv(OUTCOMES_PATH)
    summary = pd.read_csv(SUMMARY_PATH)
    candidates = pd.read_csv(CANDIDATES_PATH)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    reconciliation = json.loads(RECONCILIATION_PATH.read_text(encoding="utf-8"))

    assert manifest["status"] == "PASS_DESCRIPTIVE_SCREEN"
    assert manifest["public_redistribution_status"] == "BLOCKER_GHE_REDISTRIBUTION_LICENSE"
    assert reconciliation["status"] == "PASS_UNDER5_RECONCILIATION"
    assert all(
        row["status"] in {"success", "cached_success"}
        for row in manifest["source_status"]
        if row.get("required", False)
    )

    analysis = config["analysis"]
    assert manifest["requested_start_year"] == analysis["start_year"]
    assert manifest["requested_end_year"] == analysis["end_year"]
    expected_years = set(range(int(analysis["start_year"]), int(analysis["end_year"]) + 1))
    configured_causes = {int(spec["code"]) for spec in config["who_ghe"]["causes"]}
    required_causes = {
        int(spec["code"]) for spec in config["who_ghe"]["causes"] if spec.get("required", True)
    }
    acquired_causes = set(outcomes["cause_code"].unique())
    assert required_causes.issubset(acquired_causes)
    assert acquired_causes.issubset(configured_causes)
    assert set(outcomes["year"].unique()) == expected_years
    assert not outcomes.duplicated(["country_code", "year", "cause_code"]).any()
    assert outcomes["complete_under5_age_coverage"].astype(bool).all()
    recomputed_rate = 100000 * outcomes["under5_deaths"] / outcomes["under5_population"]
    assert np.allclose(recomputed_rate, outcomes["under5_death_rate_per_100k"], rtol=1e-10)
    expected_raw_rows = (
        int(config["who_ghe"]["expected_country_count"])
        * len(expected_years)
        * 2
    )
    for source in manifest["source_status"]:
        if source["source"] == "who_ghe" and source["status"] in {"success", "cached_success"}:
            assert source["raw_record_count"] == expected_raw_rows
            assert len(source["raw_sha256"]) == 64
            assert source["accessed_at_utc"]
            assert source["field_dictionary"]
            assert source["license_snapshot"]["status"] == "BLOCKER_GHE_REDISTRIBUTION_LICENSE"
        if source["source"] == "worldbank" and source["status"] in {"success", "cached_success"}:
            assert source["accessed_at_utc"]
            assert source["upstream_retrieved_at_utc"]
            assert source["cache_metadata_path"]
            assert source["raw_field_dictionary"]
            assert len(source["raw_sha256"]) == 64
            assert source["license_snapshot"]["world_bank_license_url"]
            assert source["license_snapshot"]["indicator_page"]
            assert source["license_snapshot"]["upstream_provider"] != "unknown"

    minimum = int(analysis["min_eligible_countries_per_required_cause"])
    eligible = summary[summary["screen_eligible"].astype(bool)]
    eligible_counts = eligible.groupby("cause_code")["country_code"].nunique().to_dict()
    assert all(int(eligible_counts.get(code, 0)) >= minimum for code in required_causes)
    assert candidates["claim_boundary"].eq(config["study"]["claim_boundary"]).all()
    assert set(candidates["screen_label"]).issubset(SCREEN_SIGNALS)
    assert candidates["requested_start_year"].eq(analysis["start_year"]).all()
    assert candidates["requested_end_year"].eq(analysis["end_year"]).all()
    coverage = pd.read_csv(Path("reports/infectious_screen/coverage_audit.csv"))
    sensitivity = pd.read_csv(Path("reports/infectious_screen/threshold_sensitivity.csv"))
    for report in [coverage, sensitivity]:
        assert report["requested_start_year"].eq(analysis["start_year"]).all()
        assert report["requested_end_year"].eq(analysis["end_year"]).all()

    print(
        json.dumps(
            {
                "status": "PASS_INFECTIOUS_SCREEN_AUDIT",
                "outcome_rows": int(len(outcomes)),
                "countries_per_cause": {
                    str(code): int(count)
                    for code, count in outcomes.groupby("cause_code")["country_code"].nunique().items()
                },
                "eligible_countries_per_cause": {
                    str(code): int(count) for code, count in eligible_counts.items()
                },
                "candidate_rows": int(len(candidates)),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
