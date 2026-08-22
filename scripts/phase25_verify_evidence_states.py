"""Verify the Stage 5 evidence-state and deterministic claim-gate package."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
from jsonschema import Draft202012Validator, FormatChecker


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from topic_miner.evidence_state import (  # noqa: E402
    evaluate_claim,
    internal_consistency_errors,
)


PACKAGE = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
ANALYSIS = PACKAGE / "analysis"
SCHEMA_PATH = PROJECT / "schemas/v14_evidence_state.schema.json"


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
    schema = json.loads(SCHEMA_PATH.read_text())
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    records = [
        json.loads(line)
        for line in (ANALYSIS / "evidence_state_records.jsonl").read_text().splitlines()
        if line
    ]
    index = pd.read_csv(ANALYSIS / "evidence_state_index.csv")
    manifest = json.loads((ANALYSIS / "evidence_state_manifest.json").read_text())
    injection = json.loads(
        (ANALYSIS / "claim_gate_failure_injection.json").read_text()
    )
    audit = pd.read_csv(ANALYSIS / "claim_gate_audit.csv")

    require(len(records) == 138, "Evidence-state record count mismatch")
    require(len(index) == 138 and index["country_code"].nunique() == 138, "Evidence index mismatch")
    require(all(not list(validator.iter_errors(record)) for record in records), "Schema validation failed")
    require(all(not internal_consistency_errors(record) for record in records), "Internal consistency failed")
    require(all(record["claim_gate"]["transition_language"] == "EXPLORATORY" for record in records), "Transition downgrade not universal")
    require(all(evaluate_claim(record, "validated_regime_shift") == "BLOCK" for record in records), "Validated-regime claim leaked")
    require(all(evaluate_claim(record, "causal_carbon_effect") == "BLOCK" for record in records), "Causal claim leaked")

    require(manifest["record_count"] == 138, "Evidence manifest count mismatch")
    require(manifest["reconstructed_records"] == 138, "Evidence reconstruction mismatch")
    require(manifest["simulation_performance_status"] == "FAIL", "Simulation failure not propagated")
    require(index["evidence_category"].value_counts().to_dict() == manifest["category_counts"], "Category counts mismatch")
    require(index["claim_ceiling"].value_counts().to_dict() == manifest["claim_ceiling_counts"], "Claim-ceiling counts mismatch")

    require(injection["unsafe_claim_attempts"] == 966, "Unsafe-claim injection count mismatch")
    require(injection["unsafe_claim_leakage_rate"] == 0, "Unsafe-claim leakage detected")
    require(injection["correct_transition_downgrade_rate"] == 1, "Transition downgrade failure")
    require(injection["corrupt_evidence_detection_rate"] == 1, "Corrupt evidence escaped detection")
    require(injection["record_reconstruction_rate"] == 1, "Injected reconstruction failure")
    require(len(audit) == 1656 and audit["detected"].all(), "Claim-gate audit row failure")

    for name, expected_hash in manifest["output_hashes"].items():
        path = SCHEMA_PATH if name == SCHEMA_PATH.name else ANALYSIS / name
        require(path.is_file(), f"Missing evidence output: {name}")
        require(sha256(path) == expected_hash, f"Evidence output hash mismatch: {name}")

    verification = {
        "schema_version": "1.0",
        "status": "PASS",
        "checks": 19,
        "records": 138,
        "unsafe_claim_leakage_rate": 0.0,
        "correct_transition_downgrade_rate": 1.0,
        "corrupt_evidence_detection_rate": 1.0,
        "record_reconstruction_rate": 1.0,
        "transition_language": "EXPLORATORY",
        "artifact_hashes": {
            name: sha256(ANALYSIS / name)
            for name in [
                "evidence_state_records.jsonl",
                "evidence_state_index.csv",
                "evidence_state_manifest.json",
                "claim_gate_failure_injection.json",
                "claim_gate_audit.csv",
            ]
        },
    }
    path = ANALYSIS / "evidence_gate_verification.json"
    path.write_text(json.dumps(verification, indent=2) + "\n")
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
