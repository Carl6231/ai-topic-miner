#!/usr/bin/env python3
from __future__ import annotations

import json
import hashlib
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml

from topic_miner.infectious_advanced import label_stability_consensus
from topic_miner.infectious_policy import assess_policy_claim


REPORT_DIR = Path("reports/infectious_advanced")
VISUAL_EVIDENCE_PATH = Path("docs/research/2026-07-19-infectious-advanced-visual-inspection.json")
ALLOWED_POLICY_STATES = {
    "SUPPORTED_ASSOCIATIONAL_EVENT_PATTERN",
    "SUGGESTIVE_EVENT_PATTERN",
    "NO_EVENT_SIGNAL",
    "BLOCKED_DONOR_COUNT",
    "BLOCKED_FIRST_STAGE",
    "BLOCKED_PREFIT",
    "BLOCKED_DATA",
    "BLOCKED_SHORT_COVID_FREE_POST_PERIOD",
    "BLOCKED_POLICY_SOURCE_PROVENANCE",
}


def require(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    failures: list[str] = []
    manifest = json.loads((REPORT_DIR / "advanced_manifest.json").read_text(encoding="utf-8"))
    base_panel_path = Path(manifest["base_panel_path"])
    base_manifest_path = Path(manifest["base_manifest_path"])
    config_path = Path(manifest["config_path"])
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    start_year = int(config["analysis"]["start_year"])
    end_year = int(config["analysis"]["end_year"])
    require(base_panel_path.exists() and sha256(base_panel_path) == manifest["base_panel_sha256"], "base panel hash changed after computation", failures)
    require(base_manifest_path.exists() and sha256(base_manifest_path) == manifest["base_manifest_sha256"], "base manifest hash changed after computation", failures)
    require(config_path.exists() and sha256(config_path) == manifest["config_sha256"], "advanced config hash changed after computation", failures)
    if base_panel_path.exists():
        require(len(pd.read_csv(base_panel_path)) == int(manifest["base_panel_rows"]), "base panel row count changed after computation", failures)
    specs = pd.read_csv(REPORT_DIR / "specification_results.csv")
    stability = pd.read_csv(REPORT_DIR / "stability_consensus.csv")
    temporal = pd.read_csv(REPORT_DIR / "discovery_validation.csv")
    sequences = pd.read_csv(REPORT_DIR / "transition_sequence.csv")
    peer = pd.read_csv(REPORT_DIR / "peer_benchmark.csv")
    policies = pd.read_csv(REPORT_DIR / "policy_event_diagnostics.csv")
    registry = pd.read_csv(REPORT_DIR / "policy_event_registry.csv")
    placebos = pd.read_csv(REPORT_DIR / "policy_event_placebos.csv")

    require(manifest["status"] == "PASS_ADVANCED_COMPUTATION", "manifest computation status is not PASS", failures)
    require(all(manifest.get("completion_gates", {}).values()), "one or more manifest completion gates failed", failures)
    spec_grid = specs[["wash_version", "composite_mode", "endpoint_window_id", "threshold"]].drop_duplicates()
    expected_specifications = 2 * len(config["analysis"]["composite_modes"]) * len(config["analysis"]["endpoint_windows"]) * len(config["analysis"]["thresholds"])
    expected_stability_rows = specs[["country_code", "cause_code"]].drop_duplicates().shape[0]
    require(len(spec_grid) == expected_specifications, f"expected {expected_specifications} specifications, observed {len(spec_grid)}", failures)
    require(len(stability) == expected_stability_rows, f"expected {expected_stability_rows} country-cause stability rows, observed {len(stability)}", failures)
    recomputed_stability = label_stability_consensus(
        specs,
        structural_support_min=float(config["analysis"]["structural_support_min"]),
        strict_support_min=float(config["analysis"]["strict_threshold_support_min"]),
        primary_threshold=float(config["analysis"]["primary_threshold"]),
    ).sort_values(["country_code", "cause_code"]).reset_index(drop=True)
    observed_stability = stability.sort_values(["country_code", "cause_code"]).reset_index(drop=True)
    require(recomputed_stability["stable_core"].equals(observed_stability["stable_core"]), "stable-core flags do not independently recompute", failures)
    require(recomputed_stability["stability_status"].equals(observed_stability["stability_status"]), "stability statuses do not independently recompute", failures)
    require(int(recomputed_stability["stable_core"].sum()) == manifest["stable_mismatch_country_cause_rows"], "stable-core count disagrees with manifest", failures)
    require(set(temporal["temporal_replication_status"]).issubset({
        "PERSISTENT", "RESOLVED_OR_NOT_REPLICATED", "EMERGENT_IN_VALIDATION", "CHANGED_TYPE", "NO_MISMATCH_IN_EITHER_PERIOD",
        "BLOCKED_BOTH_PERIODS_COVERAGE", "BLOCKED_DISCOVERY_COVERAGE", "BLOCKED_VALIDATION_COVERAGE"
    }), "unknown temporal replication status", failures)
    expected_countries = specs["country_code"].nunique()
    expected_peer_rows = int(specs.loc[specs["is_primary_spec"].fillna(False), "screen_eligible"].fillna(False).sum())
    require(sequences["country_code"].nunique() == expected_countries, f"transition analysis does not cover {expected_countries} countries", failures)
    require(len(peer) == expected_peer_rows and peer["peer_expected_mortality_improvement"].notna().all(), "peer benchmark rows/predictions incomplete", failures)
    require(len(policies) == len(config["policy_events"]), f"expected {len(config['policy_events'])} policy-event rows, observed {len(policies)}", failures)
    require(set(policies["claim_status"]).issubset(ALLOWED_POLICY_STATES), "policy output contains an unregistered claim state", failures)
    require(len(registry) == len(config["policy_events"]) and registry["source_access_status"].eq("accessible").all(), "one or more policy timing sources were not accessible", failures)
    policy_cfg = config["analysis"]["policy"]
    registry_access = registry.set_index("id")["source_access_status"].to_dict()
    for _, row in policies.iterrows():
        if registry_access.get(row["id"]) != "accessible":
            expected_claim = "BLOCKED_POLICY_SOURCE_PROVENANCE"
        elif row["claim_status"] == "BLOCKED_DATA":
            expected_claim = "BLOCKED_DATA"
        elif row["claim_status"] == "BLOCKED_DONOR_COUNT" and int(row["donor_count"]) < int(policy_cfg["min_donors"]):
            expected_claim = "BLOCKED_DONOR_COUNT"
        else:
            event_placebos = placebos[placebos["event_id"].eq(row["id"])].copy()
            require(len(event_placebos) == int(row["placebo_count"]), f"placebo reassignment count mismatch for {row['id']}", failures)
            recomputed_statistics = event_placebos["post_log_gap"] / event_placebos["pre_rmspe"].clip(lower=1e-8)
            require(
                ((recomputed_statistics - event_placebos["post_gap_over_pre_rmspe"]).abs() < 1e-8).all(),
                f"placebo standardized statistics do not recompute for {row['id']}", failures,
            )
            eligible = event_placebos["pre_rmspe"].le(
                float(policy_cfg["max_placebo_pre_rmspe_multiple"]) * max(float(row["pre_rmspe"]), 1e-8)
            )
            require(eligible.equals(event_placebos["prefit_eligible"].astype(bool)), f"placebo prefit eligibility mismatch for {row['id']}", failures)
            require(int(eligible.sum()) == int(row["placebo_prefit_eligible_count"]), f"eligible placebo count mismatch for {row['id']}", failures)
            treated_statistic = float(row["mean_post_log_mortality_gap"]) / max(float(row["pre_rmspe"]), 1e-8)
            recomputed_p = (1 + int((recomputed_statistics[eligible] <= treated_statistic).sum())) / (1 + int(eligible.sum()))
            require(abs(recomputed_p - float(row["placebo_p_one_sided"])) < 1e-10, f"placebo rank p-value mismatch for {row['id']}", failures)
            post_start, post_end = map(int, str(row["post_years"]).split("-"))
            if post_end - post_start + 1 < int(policy_cfg["post_years"]):
                expected_claim = "BLOCKED_SHORT_COVID_FREE_POST_PERIOD"
            else:
                expected_claim = assess_policy_claim(
                    int(row["donor_count"]),
                    float(row["pre_rmspe_ratio"]),
                    float(row["exposure_first_stage_pp"]),
                    float(row["placebo_p_one_sided"]),
                    float(row["mean_post_log_mortality_gap"]),
                    min_donors=int(policy_cfg["min_donors"]),
                    max_pre_rmspe_ratio=float(policy_cfg["max_pre_rmspe_ratio"]),
                    min_exposure_first_stage_pp=float(policy_cfg["min_exposure_first_stage_pp"]),
                    placebo_p_threshold=float(policy_cfg["placebo_p_threshold"]),
                )
        require(row["claim_status"] == expected_claim, f"policy gate does not recompute for {row['id']}", failures)
    for path in REPORT_DIR.glob("*.csv"):
        frame = pd.read_csv(path)
        require("requested_start_year" in frame and "requested_end_year" in frame, f"{path.name} lacks requested-period columns", failures)
        if len(frame):
            require(frame["requested_start_year"].eq(start_year).all() and frame["requested_end_year"].eq(end_year).all(), f"{path.name} has inconsistent requested-period values", failures)
    for path in manifest["figures"]:
        require(Path(path).exists() and Path(path).stat().st_size > 10_000, f"figure missing or too small: {path}", failures)
    require(VISUAL_EVIDENCE_PATH.exists(), "visual-inspection evidence is missing", failures)
    if VISUAL_EVIDENCE_PATH.exists():
        visual = json.loads(VISUAL_EVIDENCE_PATH.read_text(encoding="utf-8"))
        require(visual.get("status") == "PASS_VISUAL_INSPECTION", "visual inspection did not pass", failures)
        recorded = {item["path"]: item["sha256"] for item in visual.get("figures", [])}
        for path in manifest["figures"]:
            observed_hash = sha256(Path(path))
            require(recorded.get(path) == observed_hash, f"visual evidence hash is stale for {path}", failures)
    require((REPORT_DIR / "MANUSCRIPT_DRAFT.md").exists(), "manuscript draft missing", failures)
    require((REPORT_DIR / "ADVANCED_RUN_REPORT.md").exists(), "run report missing", failures)
    test_run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        text=True,
        capture_output=True,
        check=False,
    )
    require(test_run.returncode == 0, f"full test suite failed: {test_run.stdout[-500:]} {test_run.stderr[-500:]}", failures)
    if failures:
        print(json.dumps({"status": "FAIL", "failures": failures}, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    print(json.dumps({
        "status": "PASS",
        "specifications": len(spec_grid),
        "stable_mismatch_rows": int(stability["stable_core"].sum()),
        "persistent_temporal_rows": int(temporal["temporal_replication_status"].eq("PERSISTENT").sum()),
        "stable_sequence_countries": int(sequences.drop_duplicates("country_code")["sequence_stable"].sum()),
        "policy_claim_states": policies["claim_status"].value_counts().to_dict(),
        "full_test_suite": test_run.stdout.strip().splitlines()[-1] if test_run.stdout.strip() else "no output",
        "visual_inspection": visual.get("status") if VISUAL_EVIDENCE_PATH.exists() else "missing",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
