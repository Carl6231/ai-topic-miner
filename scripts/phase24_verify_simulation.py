"""Verify Stage 4 simulation closure, truth definitions and gate outputs."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from scripts.phase22_validate_protocol import validate_protocol  # noqa: E402


PACKAGE = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
ANALYSIS = PACKAGE / "analysis"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    lock = validate_protocol()
    manifest = json.loads((ANALYSIS / "simulation_manifest.json").read_text())
    gates = json.loads((ANALYSIS / "simulation_gate.json").read_text())
    raw = pd.read_csv(ANALYSIS / "simulation_certainty_stability_raw.csv")
    summary = pd.read_csv(ANALYSIS / "simulation_certainty_stability_summary.csv")
    gate_table = pd.read_csv(ANALYSIS / "simulation_gate_table.csv")

    require(manifest["protocol_sha256"] == lock["protocol_sha256"], "Simulation protocol hash drift")
    require(len(raw) == 3600, "Expected 3,600 simulated datasets")
    require(summary.shape[0] == 12, "Expected 12 simulation cells")
    require(raw.groupby(["family", "noise_sd", "missing_fraction"]).ngroups == 12, "Simulation-cell count mismatch")
    require((raw.groupby(["family", "noise_sd", "missing_fraction"]).size() == 300).all(), "A simulation cell does not contain 300 datasets")
    require(raw["family"].nunique() == 3, "Expected three DGP families")
    require(len(list((ANALYSIS / "simulation_checkpoints").glob("*.csv"))) == 12, "Checkpoint count mismatch")

    stable = raw[raw["family"].eq("STABLE_FAR_FROM_BOUNDARY")]
    boundary = raw[
        raw["family"].eq("BOUNDARY_SENSITIVE_NO_REGIME_SHIFT")
    ]
    regime = raw[raw["family"].eq("GENUINE_REGIME_SHIFT")]
    require((stable["true_early_state"] == stable["true_late_state"]).all(), "Stable-family truth mismatch")
    require((boundary["true_early_state"] == boundary["true_late_state"]).all(), "Boundary-family truth mismatch")
    require((regime["true_early_state"] != regime["true_late_state"]).all(), "Regime-family truth mismatch")
    require((~stable["true_regime_shift"]).all(), "Stable family marked as a regime shift")
    require((~boundary["true_regime_shift"]).all(), "Boundary family marked as a regime shift")
    require(regime["true_regime_shift"].all(), "Genuine regime family lacks truth shift")

    require(len(gate_table) == 5, "Expected five locked simulation gates")
    require(gates["overall_status"] == "FAIL", "Observed simulation status changed")
    require(gates["claim_action"] == "TRANSITION_LABELS_EXPLORATORY", "Claim downgrade mismatch")
    require(gates["failed_gates"] == ["regime_shift_confident_transition_sensitivity"], "Unexpected failed-gate set")
    require((gate_table["total"] == 900).all(), "Gate denominators must pool three complete-data cells")
    require(((gate_table["estimate"] >= 0) & (gate_table["estimate"] <= 1)).all(), "Gate estimate outside [0,1]")
    require(((gate_table["wilson_95_low"] >= 0) & (gate_table["wilson_95_high"] <= 1)).all(), "Wilson interval outside [0,1]")

    for name, expected_hash in manifest["output_hashes"].items():
        path = ANALYSIS / name
        require(path.is_file(), f"Missing simulation output: {name}")
        require(sha256(path) == expected_hash, f"Simulation output hash mismatch: {name}")

    failed = gate_table[gate_table["status"].eq("FAIL")]
    print(
        json.dumps(
            {
                "status": "PASS_WITH_CLAIM_DOWNGRADE",
                "checks": 21,
                "datasets": len(raw),
                "cells": len(summary),
                "performance_gates_passed": int((gate_table["status"] == "PASS").sum()),
                "performance_gates_failed": int(len(failed)),
                "claim_action": gates["claim_action"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
