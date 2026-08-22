"""Inventory every v13 analytical artifact and assign one v14 disposition."""

from __future__ import annotations

import csv
import json
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
V13 = PROJECT / "reports/manuscript_package_v13_method_revision"
V14 = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
OUTPUT = V14 / "disposition/v13_artifact_disposition.csv"
MANIFEST = V14 / "disposition/disposition_manifest.json"


def disposition(relative: str) -> tuple[str, str, str, str]:
    name = Path(relative).name
    if relative.startswith("analysis/"):
        if name == "trajectory_audit.csv":
            return (
                "MAIN",
                "REBUILD_FROM_V14",
                "Full-window trajectory state is limited context for the time-indexed comparison.",
                "analysis/window_state_membership.csv",
            )
        if name in {
            "bootstrap_membership.csv",
            "benchmark_classifications.csv",
            "benchmark_agreement.csv",
        }:
            return (
                "SUPPLEMENT",
                "REBUILD_FROM_V14",
                "Supports within-window uncertainty or estimator robustness without defining the primary result.",
                "analysis/window_state_membership.csv; analysis/deterministic_estimator_sensitivity.csv",
            )
        if name.startswith("causal_policy_"):
            return (
                "ARCHIVE",
                "PRESERVE_FAILED_IDENTIFICATION",
                "Policy design failed identification and is outside the certainty-stability question.",
                "none",
            )
        if name.startswith(("kaya_", "panel_", "gamm_", "trajectory_mixture_", "spatial_")) or name == "annual_panel_analysis.csv":
            return (
                "ARCHIVE",
                "REMOVE_FROM_SUBMISSION",
                "Indirect or competing model does not directly test the locked primary distinction.",
                "none",
            )
        if name.startswith(("time_validation_", "simulation_")):
            return (
                "ARCHIVE",
                "SUPERSEDED",
                "Replaced by v14 equal-window probability overlap or three-family simulation.",
                "analysis/country_certainty_stability.csv; analysis/simulation_gate.json",
            )
        if name in {"analysis_manifest.json", "country_method_audit.jsonl"}:
            return (
                "ARCHIVE",
                "SUPERSEDED",
                "Replaced by the v14 protocol-locked manifest and evidence-state contract.",
                "analysis/analysis_manifest.json; analysis/evidence_state_records.jsonl",
            )
    if relative.startswith("figures/"):
        if name.startswith("Figure_1_annual_trajectories_breakpoints"):
            return (
                "SUPPLEMENT",
                "REBUILD_NOT_REUSE",
                "Trajectory diagnostics remain useful but the old layout is not thesis-specific.",
                "Stage 8 supplementary trajectory figure",
            )
        return (
            "ARCHIVE",
            "REMOVE_OR_SUPERSEDE",
            "Old figure is multimodel, policy-oriented, superseded or a build/support artifact.",
            "Stage 8 v14 figures where applicable",
        )
    if relative.startswith("tables/"):
        if name in {
            "Table_1_trajectory_states_uncertainty.csv",
            "Table_2_benchmark_time_validation.csv",
        }:
            return (
                "SUPPLEMENT",
                "REBUILD_NOT_REUSE",
                "Trajectory uncertainty and estimator checks support but do not define the primary answer.",
                "Stage 8 supplementary tables",
            )
        return (
            "ARCHIVE",
            "REMOVE_OR_SUPERSEDE",
            "Old table belongs to a competing model or superseded validation route.",
            "Stage 8 v14 tables where applicable",
        )
    raise RuntimeError(f"No disposition rule for {relative}")


def main() -> None:
    roots = [V13 / "analysis", V13 / "figures", V13 / "tables"]
    files = sorted(
        path
        for root in roots
        for path in root.iterdir()
        if path.is_file()
    )
    rows = []
    for path in files:
        relative = str(path.relative_to(V13))
        destination, action, reason, replacement = disposition(relative)
        rows.append(
            {
                "source_file": relative,
                "destination": destination,
                "action": action,
                "reason": reason,
                "v14_replacement": replacement,
                "reuse_as_is": False,
            }
        )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    counts = {}
    for row in rows:
        counts[row["destination"]] = counts.get(row["destination"], 0) + 1
    manifest = {
        "schema_version": "1.0",
        "status": "PASS",
        "v13_artifacts_in_scope": len(files),
        "artifacts_with_one_disposition": len(rows),
        "destination_counts": counts,
        "as_is_reuse_count": sum(row["reuse_as_is"] for row in rows),
        "decision_rule": "Main only when directly necessary for the certainty-stability question; supplement for robustness/audit; archive otherwise.",
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
