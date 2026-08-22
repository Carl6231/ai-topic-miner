"""Verify closure and protocol fidelity of the v14 Stage 3 outputs."""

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
    manifest = json.loads((ANALYSIS / "analysis_manifest.json").read_text())
    sensitivity_manifest = json.loads(
        (ANALYSIS / "sensitivity_manifest.json").read_text()
    )
    window = pd.read_csv(ANALYSIS / "window_state_membership.csv")
    country = pd.read_csv(ANALYSIS / "country_certainty_stability.csv")
    state = pd.read_csv(ANALYSIS / "state_summary.csv")
    hard = pd.read_csv(ANALYSIS / "hard_transition_matrix.csv")
    expected = pd.read_csv(ANALYSIS / "probabilistic_transition_matrix.csv")
    summary = json.loads((ANALYSIS / "primary_summary.json").read_text())
    sensitivities = pd.read_csv(ANALYSIS / "sensitivity_summary.csv")
    deterministic = pd.read_csv(
        ANALYSIS / "deterministic_estimator_sensitivity_summary.csv"
    )
    rolling = pd.read_csv(ANALYSIS / "rolling_window_summary.csv")

    require(manifest["protocol_sha256"] == lock["protocol_sha256"], "Analysis protocol hash drift")
    require(sensitivity_manifest["protocol_sha256"] == lock["protocol_sha256"], "Sensitivity protocol hash drift")
    require(len(window) == 414, "Window-state row count is not 414")
    require(window["country_code"].nunique() == 138, "Window-state country count is not 138")
    require(set(window["window"]) == {"full", "early", "late"}, "Window set drift")
    require((window.groupby("country_code").size() == 3).all(), "A country lacks one of three windows")
    probability_columns = [column for column in window if column.startswith("prob_")]
    require(len(probability_columns) == 9, "Membership output does not contain nine probabilities")
    require(np.allclose(window[probability_columns].sum(axis=1), 1.0), "Membership probability closure failed")

    require(len(country) == 138, "Country certainty-stability row count is not 138")
    require(hard["country_count"].sum() == 138, "Hard transition closure failed")
    require(np.isclose(expected["expected_country_mass"].sum(), 138), "Probabilistic transition closure failed")
    for window_name in ["full", "early", "late"]:
        observed = window[window["window"].eq(window_name)][
            "deterministic_joint_state"
        ].value_counts()
        recorded = state[state["window"].eq(window_name)].set_index("joint_state")[
            "country_count"
        ]
        require(
            all(int(recorded.get(label, 0)) == int(count) for label, count in observed.items()),
            f"State-summary closure failed: {window_name}",
        )
        require(int(recorded.sum()) == 138, f"State-summary total failed: {window_name}")

    high = country[country["high_certainty_both_windows"]]
    transitions = high[~high["hard_state_stable"]]
    strict = country[
        country["evidence_category"].eq("HIGH_CERTAINTY_LOW_STABILITY")
    ]
    require(len(high) == summary["high_certainty_both_windows_n"], "High-certainty summary mismatch")
    require(len(transitions) == summary["different_state_among_high_certainty_n"], "Transition summary mismatch")
    require(len(strict) == summary["high_certainty_low_stability_n"], "Strict subgroup summary mismatch")
    require(
        (strict["early_state"] != strict["late_state"]).all(),
        "Strict low-stability subgroup contains an identical hard state",
    )

    require(sensitivities["profile"].nunique() == 15, "Expected 15 probabilistic/threshold profiles")
    require(
        set(sensitivities["claim_level"]) == {"REPRODUCIBLE_SUBGROUP"},
        "A sensitivity profile changed the empirical claim level",
    )
    require(deterministic["variant"].nunique() == 5, "Expected five deterministic estimator profiles")
    require(len(rolling) == 138, "Rolling-window country summary is incomplete")
    require(len(list((ANALYSIS / "sensitivity_checkpoints").glob("*.csv"))) == 9, "Sensitivity checkpoint count mismatch")

    for relative, expected_hash in manifest["outputs"].items():
        path = PACKAGE / relative
        require(path.is_file(), f"Missing manifest output: {relative}")
        require(sha256(path) == expected_hash, f"Manifest output hash mismatch: {relative}")
    for name, expected_hash in sensitivity_manifest["output_hashes"].items():
        path = ANALYSIS / name
        require(path.is_file(), f"Missing sensitivity output: {name}")
        require(sha256(path) == expected_hash, f"Sensitivity output hash mismatch: {name}")

    print(
        json.dumps(
            {
                "status": "PASS",
                "checks": 24,
                "countries": len(country),
                "country_windows": len(window),
                "high_certainty_both": len(high),
                "strict_high_certainty_low_stability": len(strict),
                "sensitivity_profiles": sensitivities["profile"].nunique(),
                "deterministic_profiles": deterministic["variant"].nunique(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
