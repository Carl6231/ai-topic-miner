#!/usr/bin/env python3
"""Verify aggregate DHS model outputs against the locked analytic dataset."""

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
    result_dir = Path("reports/dhs_cross_scale/results")
    lock_path = Path(
        "reports/dhs_cross_scale/analytic_lock/analytic_data_manifest.json"
    )
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    estimates_path = result_dir / "survey_model_estimates.csv"
    meta_path = result_dir / "meta_analysis_summary.csv"
    run_path = result_dir / "model_run_manifest.json"
    estimates = pd.read_csv(estimates_path)
    meta = pd.read_csv(meta_path)
    run = json.loads(run_path.read_text(encoding="utf-8"))
    secondary_tests = pd.read_csv(result_dir / "secondary_tests_fdr.csv")

    primary = estimates.loc[
        estimates["model_id"].eq("primary_strict_v022")
        & estimates["status"].eq("PASS")
    ].copy()
    primary_meta = meta.loc[
        meta["model_id"].eq("primary_strict_v022")
        & meta["method"].eq("REML")
    ]
    forbidden_columns = {
        "case_id",
        "v001",
        "v002",
        "v003",
        "v021",
        "v022",
        "v023",
        "v024",
    }
    checks = {
        "analytic_lock_passed": lock["status"] == "PASS_DHS_ANALYTIC_DATA_LOCK",
        "model_run_passed": run["status"] == "PASS_DHS_MODEL_EXECUTION",
        "restricted_input_hash_matches_lock": (
            sha256(Path(run["input_path"]))
            == lock["hashes"]["restricted_output_sha256"]
        ),
        "primary_survey_count_is_15": len(primary) == 15,
        "primary_row_count_matches_lock": (
            int(primary["n"].sum()) == int(lock["primary_analysis_count"])
        ),
        "primary_event_gate_passed": (
            primary[["exposure_0_events", "exposure_1_events"]].min().min() >= 10
        ),
        "primary_group_gate_passed": (
            primary[["exposure_0_count", "exposure_1_count"]].min().min() >= 100
        ),
        "primary_effects_finite": primary[
            ["log_pr", "se", "pr", "ci_low", "ci_high"]
        ].notna().all().all(),
        "primary_confidence_intervals_ordered": (
            (primary["ci_low"] <= primary["pr"])
            & (primary["pr"] <= primary["ci_high"])
        ).all(),
        "primary_meta_unique_and_passed": (
            len(primary_meta) == 1
            and primary_meta.iloc[0]["status"] == "PASS"
            and int(primary_meta.iloc[0]["k"]) == 15
        ),
        "prediction_interval_ordered": (
            len(primary_meta) == 1
            and primary_meta.iloc[0]["prediction_low"]
            <= primary_meta.iloc[0]["pooled_pr"]
            <= primary_meta.iloc[0]["prediction_high"]
        ),
        "negative_control_present": (
            meta["model_id"].eq("negative_control_child_sex_v022").sum() == 1
        ),
        "alternate_strata_present": (
            meta["model_id"].eq("primary_strict_v023").sum() == 1
        ),
        "four_state_meta_results_present": (
            meta["model_id"].str.startswith("four_state_").sum() == 3
        ),
        "interaction_meta_present": (
            meta["model_id"].eq("residence_interaction_v022").sum() == 1
        ),
        "secondary_fdr_is_valid": (
            len(secondary_tests) == 5
            and secondary_tests["p_fdr"].between(0, 1).all()
        ),
        "no_row_level_identifiers_in_aggregate_outputs": forbidden_columns.isdisjoint(
            estimates.columns
        ),
    }
    checks = {key: bool(value) for key, value in checks.items()}
    status = (
        "PASS_DHS_MODEL_VERIFICATION"
        if all(checks.values())
        else "FAIL_DHS_MODEL_VERIFICATION"
    )
    output_files = [
        estimates_path,
        meta_path,
        result_dir / "leave_one_survey_out.csv",
        result_dir / "leave_one_country_out.csv",
        result_dir / "four_state_estimates.csv",
        result_dir / "residence_interaction_estimates.csv",
        result_dir / "child_age_interaction_tests.csv",
        result_dir / "secondary_tests_fdr.csv",
        run_path,
    ]
    manifest = {
        "status": status,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "primary_survey_count": len(primary),
        "primary_analysis_count": int(primary["n"].sum()),
        "minimum_primary_group_events": int(
            primary[["exposure_0_events", "exposure_1_events"]].min().min()
        ),
        "outputs": {
            path.name: {"sha256": sha256(path), "bytes": path.stat().st_size}
            for path in output_files
        },
    }
    output_path = result_dir / "model_verification_manifest.json"
    output_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    if status != "PASS_DHS_MODEL_VERIFICATION":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
