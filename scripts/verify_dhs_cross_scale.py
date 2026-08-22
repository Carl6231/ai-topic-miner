#!/usr/bin/env python3
"""Verify the disclosure-safe DHS/WHO/WDI cross-scale outputs."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    output_dir = Path("reports/dhs_cross_scale/cross_scale")
    summary_path = output_dir / "cross_scale_summary.json"
    matched_path = output_dir / "survey_cross_scale_match.csv"
    intervals_path = output_dir / "interval_concordance.csv"
    trajectories_path = output_dir / "country_trajectory_summary.csv"
    bounds_path = output_dir / "unknown_exposure_assignment_bounds.csv"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    matched = pd.read_csv(matched_path)
    intervals = pd.read_csv(intervals_path)
    trajectories = pd.read_csv(trajectories_path)
    bounds = pd.read_csv(bounds_path)
    checks = {
        "builder_passed": summary["status"] == "PASS_CROSS_SCALE_TRIANGULATION",
        "matched_16_surveys": len(matched) == 16,
        "matched_15_primary_effects": matched["primary_pr"].notna().sum() == 15,
        "all_national_matches_exact": (
            matched["national_match_year_difference"].eq(0).all()
        ),
        "national_service_components_complete_at_survey_year": matched[
            [
                "basic_drinking_water",
                "basic_sanitation",
                "clean_cooking_access",
                "electricity_access",
            ]
        ].notna().all().all(),
        "mortality_outcomes_complete_at_survey_year": matched[
            [
                "diarrhoeal_death_rate_per_100k",
                "lri_death_rate_per_100k",
            ]
        ].notna().all().all(),
        "eleven_within_country_intervals": len(intervals) == 11,
        "five_country_trajectory_rows": len(trajectories) == 5,
        "two_unknown_assignment_scenarios_per_survey": (
            len(bounds) == 32
            and bounds.groupby("survey_id")["scenario"].nunique().eq(2).all()
        ),
        "summary_restricted_data_hash_current": (
            summary["hashes"]["restricted_data_sha256"]
            == sha256(
                Path("data/restricted/dhs/derived/dhs_child_harmonized.csv.gz")
            )
        ),
        "summary_survey_estimates_hash_current": (
            summary["hashes"]["survey_estimates_sha256"]
            == sha256(
                Path(
                    "reports/dhs_cross_scale/results/"
                    "survey_model_estimates.csv"
                )
            )
        ),
        "correlations_marked_descriptive_only": all(
            value["inference"]
            == "descriptive_only_nonindependent_country_survey_points"
            for value in summary["correlations"].values()
        ),
    }
    checks = {key: bool(value) for key, value in checks.items()}
    status = (
        "PASS_CROSS_SCALE_VERIFICATION"
        if all(checks.values())
        else "FAIL_CROSS_SCALE_VERIFICATION"
    )
    outputs = [
        summary_path,
        matched_path,
        intervals_path,
        trajectories_path,
        bounds_path,
    ]
    manifest = {
        "status": status,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "outputs": {
            path.name: {"sha256": sha256(path), "bytes": path.stat().st_size}
            for path in outputs
        },
    }
    manifest_path = output_dir / "cross_scale_verification_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    if status != "PASS_CROSS_SCALE_VERIFICATION":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
