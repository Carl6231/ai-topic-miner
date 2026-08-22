"""Run the locked Stage 4 certainty-stability simulation validation."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT))

from scripts.phase22_validate_protocol import validate_protocol  # noqa: E402
from topic_miner.certainty_stability import (  # noqa: E402
    bootstrap_window_membership,
    deterministic_seed,
    evidence_category,
    state_match_probability,
    wilson_interval,
)
from topic_miner.certainty_stability_simulation import simulate_pair  # noqa: E402


PACKAGE = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
PROTOCOL_PATH = PACKAGE / "protocol/statistical_analysis_protocol.json"
ANALYSIS = PACKAGE / "analysis"
CHECKPOINTS = ANALYSIS / "simulation_checkpoints"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def cell_seed(global_seed: int, family: str, noise: float, missing: float, replicate: int) -> int:
    text = f"{global_seed}|{family}|{noise:.3f}|{missing:.2f}|{replicate}".encode()
    return int.from_bytes(hashlib.sha256(text).digest()[:8], "big") % (2**32 - 1)


def apply_missingness(
    years: np.ndarray,
    carbon: np.ndarray,
    energy: np.ndarray,
    fraction: float,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if fraction <= 0:
        return years, carbon, energy
    removable = np.array(
        [index for index in range(len(years)) if index not in {0, 16, 17, 33}]
    )
    remove_n = int(round(len(years) * fraction))
    removed = rng.choice(removable, size=remove_n, replace=False)
    keep = np.ones(len(years), dtype=bool)
    keep[removed] = False
    return years[keep], carbon[keep], energy[keep]


def simulate_cell(
    protocol: dict, family: str, noise: float, missing: float
) -> pd.DataFrame:
    name = f"{family}__sd_{noise:.3f}__missing_{missing:.2f}".replace(".", "p")
    checkpoint = CHECKPOINTS / f"{name}.csv"
    datasets = int(protocol["simulation"]["datasets_per_family_noise_cell"])
    if checkpoint.is_file():
        cached = pd.read_csv(checkpoint)
        if len(cached) == datasets:
            print(f"REUSE {name}", flush=True)
            return cached
    thresholds = protocol["certainty_stability"]
    trajectory = protocol["trajectory"]
    bootstrap_replicates = int(
        protocol["simulation"]["membership_replicates_per_window"]
    )
    block_length = int(protocol["membership_bootstrap"]["block_length"])
    global_seed = int(protocol["global_random_seed"])
    all_years = np.arange(1990, 2024)
    rows = []
    for replicate in range(datasets):
        seed = cell_seed(global_seed, family, noise, missing, replicate)
        rng = np.random.default_rng(seed)
        simulated = simulate_pair(family, noise, rng)
        years, carbon, energy = apply_missingness(
            all_years,
            simulated.carbon,
            simulated.energy,
            missing,
            rng,
        )
        memberships = {}
        for period, start, end in [("early", 1990, 2006), ("late", 2007, 2023)]:
            mask = (years >= start) & (years <= end)
            memberships[period] = bootstrap_window_membership(
                years[mask],
                carbon[mask],
                energy[mask],
                replicates=bootstrap_replicates,
                block_length=block_length,
                stable_fraction=float(trajectory["stable_fraction"]),
                bic_improvement=float(trajectory["required_bic_improvement"]),
                random_state=deterministic_seed(
                    global_seed + seed, f"SIM{replicate}", period
                ),
            )[2]
        early = memberships["early"]
        late = memberships["late"]
        stability = state_match_probability(early.probabilities, late.probabilities)
        category = evidence_category(
            early,
            late,
            stability,
            high_certainty=float(thresholds["high_certainty_min"]),
            low_stability=float(thresholds["low_stability_max"]),
            high_stability=float(thresholds["high_stability_min"]),
        )
        confident_transition = category == "HIGH_CERTAINTY_LOW_STABILITY"
        boundary_downgrade = category in {
            "WITHIN_WINDOW_UNCERTAIN",
            "HIGH_CERTAINTY_INTERMEDIATE_STABILITY",
        }
        rows.append(
            {
                "family": family,
                "noise_sd": noise,
                "missing_fraction": missing,
                "replicate": replicate,
                "true_early_state": simulated.true_early_state,
                "true_late_state": simulated.true_late_state,
                "true_regime_shift": simulated.true_regime_shift,
                "estimated_early_state": early.deterministic_state,
                "estimated_late_state": late.deterministic_state,
                "estimated_hard_transition": early.deterministic_state
                != late.deterministic_state,
                "early_certainty": early.assigned_probability,
                "late_certainty": late.assigned_probability,
                "early_modal_agreement": early.modal_agreement,
                "late_modal_agreement": late.modal_agreement,
                "temporal_stability_probability": stability,
                "evidence_category": category,
                "confident_transition": confident_transition,
                "boundary_downgrade": boundary_downgrade,
                "early_state_correct": early.deterministic_state
                == simulated.true_early_state,
                "late_state_correct": late.deterministic_state
                == simulated.true_late_state,
            }
        )
    frame = pd.DataFrame(rows)
    frame.to_csv(checkpoint, index=False)
    print(f"DONE {name}", flush=True)
    return frame


def rate_interval(successes: int, total: int) -> tuple[float, float, float]:
    low, high = wilson_interval(successes, total)
    return successes / total, low, high


def summarize(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (family, noise, missing), group in raw.groupby(
        ["family", "noise_sd", "missing_fraction"], sort=False
    ):
        n = len(group)
        metrics = {
            "confident_transition_rate": int(group["confident_transition"].sum()),
            "hard_transition_rate": int(group["estimated_hard_transition"].sum()),
            "boundary_downgrade_rate": int(group["boundary_downgrade"].sum()),
            "early_state_accuracy": int(group["early_state_correct"].sum()),
            "late_state_accuracy": int(group["late_state_correct"].sum()),
        }
        row: dict[str, object] = {
            "family": family,
            "noise_sd": noise,
            "missing_fraction": missing,
            "n_datasets": n,
            "median_temporal_stability_probability": float(
                group["temporal_stability_probability"].median()
            ),
        }
        for metric, successes in metrics.items():
            estimate, low, high = rate_interval(successes, n)
            row[metric] = estimate
            row[f"{metric}_wilson_95_low"] = low
            row[f"{metric}_wilson_95_high"] = high
        rows.append(row)
    return pd.DataFrame(rows)


def gate_results(protocol: dict, raw: pd.DataFrame) -> dict[str, object]:
    complete = raw[raw["missing_fraction"].eq(0)].copy()
    stable = complete[
        complete["family"].eq("STABLE_FAR_FROM_BOUNDARY")
    ]
    boundary = complete[
        complete["family"].eq("BOUNDARY_SENSITIVE_NO_REGIME_SHIFT")
    ]
    regime = complete[complete["family"].eq("GENUINE_REGIME_SHIFT")]
    gates = protocol["simulation"]["gates"]
    definitions = [
        (
            "stable_confident_false_transition",
            int(stable["confident_transition"].sum()),
            len(stable),
            "max",
            float(gates["stable_confident_false_transition_max"]),
        ),
        (
            "regime_shift_false_persistence",
            int((~regime["estimated_hard_transition"]).sum()),
            len(regime),
            "max",
            float(gates["regime_shift_false_persistence_max"]),
        ),
        (
            "regime_shift_confident_transition_sensitivity",
            int(regime["confident_transition"].sum()),
            len(regime),
            "min",
            float(gates["regime_shift_confident_transition_sensitivity_min"]),
        ),
        (
            "boundary_unsafe_confident_transition",
            int(boundary["confident_transition"].sum()),
            len(boundary),
            "max",
            float(gates["boundary_unsafe_confident_transition_max"]),
        ),
        (
            "boundary_downgrade_rate",
            int(boundary["boundary_downgrade"].sum()),
            len(boundary),
            "min",
            float(gates["boundary_downgrade_rate_min"]),
        ),
    ]
    results = []
    for name, successes, total, operator, threshold in definitions:
        estimate, low, high = rate_interval(successes, total)
        passed = estimate <= threshold if operator == "max" else estimate >= threshold
        results.append(
            {
                "gate": name,
                "successes": successes,
                "total": total,
                "estimate": estimate,
                "wilson_95_low": low,
                "wilson_95_high": high,
                "operator": operator,
                "threshold": threshold,
                "status": "PASS" if passed else "FAIL",
            }
        )
    overall = all(result["status"] == "PASS" for result in results)
    failed = [result["gate"] for result in results if result["status"] == "FAIL"]
    if "boundary_downgrade_rate" in failed or "boundary_unsafe_confident_transition" in failed:
        claim_action = "CONTINUOUS_ONLY_BOUNDARY_DOWNGRADE"
    elif "regime_shift_confident_transition_sensitivity" in failed or "regime_shift_false_persistence" in failed:
        claim_action = "TRANSITION_LABELS_EXPLORATORY"
    elif failed:
        claim_action = "SIMULATION_CLAIM_DOWNGRADE"
    else:
        claim_action = "NO_DOWNGRADE"
    return {
        "schema_version": "1.0",
        "gate_population": "pooled complete-data cells across all three prespecified noise levels",
        "overall_status": "PASS" if overall else "FAIL",
        "claim_action": claim_action,
        "failed_gates": failed,
        "gates": results,
    }


def main() -> None:
    lock = validate_protocol()
    protocol = json.loads(PROTOCOL_PATH.read_text())
    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    frames = []
    families = protocol["simulation"]["families"]
    noise_levels = protocol["simulation"]["residual_sd"]
    for family in families:
        for noise in noise_levels:
            frames.append(simulate_cell(protocol, family, float(noise), 0.0))
        frames.append(
            simulate_cell(
                protocol,
                family,
                0.055,
                float(protocol["simulation"]["missing_internal_fraction_sensitivity"]),
            )
        )
    raw = pd.concat(frames, ignore_index=True)
    summary = summarize(raw)
    gates = gate_results(protocol, raw)

    raw_path = ANALYSIS / "simulation_certainty_stability_raw.csv"
    summary_path = ANALYSIS / "simulation_certainty_stability_summary.csv"
    gate_path = ANALYSIS / "simulation_gate.json"
    gate_table_path = ANALYSIS / "simulation_gate_table.csv"
    raw.to_csv(raw_path, index=False)
    summary.to_csv(summary_path, index=False)
    gate_path.write_text(json.dumps(gates, indent=2) + "\n")
    pd.DataFrame(gates["gates"]).to_csv(gate_table_path, index=False)
    manifest = {
        "schema_version": "1.0",
        "status": gates["overall_status"],
        "protocol_sha256": lock["protocol_sha256"],
        "cells": int(raw.groupby(["family", "noise_sd", "missing_fraction"]).ngroups),
        "datasets": len(raw),
        "checkpoint_files": len(list(CHECKPOINTS.glob("*.csv"))),
        "output_hashes": {
            path.name: sha256(path)
            for path in [raw_path, summary_path, gate_path, gate_table_path]
        },
    }
    manifest_path = ANALYSIS / "simulation_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            {
                "status": gates["overall_status"],
                "datasets": len(raw),
                "cells": manifest["cells"],
                "claim_action": gates["claim_action"],
                "failed_gates": gates["failed_gates"],
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
