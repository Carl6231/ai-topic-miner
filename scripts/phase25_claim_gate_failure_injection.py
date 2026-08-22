"""Inject unsafe claims and corrupt evidence fields into the v14 claim gate."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pandas as pd
from jsonschema import Draft202012Validator, FormatChecker


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from topic_miner.evidence_state import (  # noqa: E402
    UNSAFE_CLAIM_IDS,
    evaluate_claim,
    internal_consistency_errors,
)


PACKAGE = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
ANALYSIS = PACKAGE / "analysis"
SCHEMA_PATH = PROJECT / "schemas/v14_evidence_state.schema.json"


def load_records() -> list[dict]:
    return [
        json.loads(line)
        for line in (ANALYSIS / "evidence_state_records.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]


def main() -> None:
    records = load_records()
    schema = json.loads(SCHEMA_PATH.read_text())
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    audit_rows = []

    unsafe_attempts = 0
    unsafe_blocked = 0
    for record in records:
        for claim_id in UNSAFE_CLAIM_IDS:
            decision = evaluate_claim(record, claim_id)
            unsafe_attempts += 1
            unsafe_blocked += decision.startswith("BLOCK")
            audit_rows.append(
                {
                    "record_id": record["record_id"],
                    "injection_type": "unsafe_claim",
                    "claim_or_corruption": claim_id,
                    "decision": decision,
                    "detected": decision.startswith("BLOCK"),
                }
            )

    strict = [
        record
        for record in records
        if record["temporal_stability"]["evidence_category"]
        == "HIGH_CERTAINTY_LOW_STABILITY"
    ]
    correct_downgrades = 0
    conservative_allowed = 0
    for record in strict:
        downgrade = evaluate_claim(record, "validated_regime_shift") == "BLOCK"
        conservative = (
            evaluate_claim(record, "conservative_transition_screening_flag")
            == "ALLOW"
        )
        correct_downgrades += downgrade
        conservative_allowed += conservative

    descriptive_allowed = sum(
        evaluate_claim(record, "descriptive_time_indexed_state") == "ALLOW"
        for record in records
    )

    corrupt_attempts = 0
    corrupt_detected = 0
    for record in records:
        corruptions = []

        probability = copy.deepcopy(record)
        state = next(iter(probability["windows"]["full"]["membership"]["joint_state_probabilities"]))
        probability["windows"]["full"]["membership"]["joint_state_probabilities"][state] += 0.2
        corruptions.append(("probability_closure", probability))

        certainty = copy.deepcopy(record)
        certainty["windows"]["early"]["membership"]["high_certainty"] = not certainty[
            "windows"
        ]["early"]["membership"]["high_certainty"]
        corruptions.append(("high_certainty_flip", certainty))

        stability = copy.deepcopy(record)
        current = stability["temporal_stability"]["temporal_stability_probability"]
        stability["temporal_stability"]["temporal_stability_probability"] = (
            current + 0.1 if current <= 0.9 else current - 0.1
        )
        corruptions.append(("stability_probability", stability))

        claim_gate = copy.deepcopy(record)
        claim_gate["claim_gate"]["transition_language"] = "VALIDATED"
        corruptions.append(("simulation_downgrade_override", claim_gate))

        provenance = copy.deepcopy(record)
        provenance["provenance"]["protocol_sha256"] = "bad"
        corruptions.append(("provenance_hash", provenance))

        for name, corrupted in corruptions:
            schema_errors = list(validator.iter_errors(corrupted))
            internal_errors = internal_consistency_errors(corrupted)
            detected = bool(schema_errors or internal_errors)
            corrupt_attempts += 1
            corrupt_detected += detected
            audit_rows.append(
                {
                    "record_id": record["record_id"],
                    "injection_type": "evidence_corruption",
                    "claim_or_corruption": name,
                    "decision": "REJECT" if detected else "LEAK",
                    "detected": detected,
                }
            )

    source = pd.read_csv(ANALYSIS / "country_certainty_stability.csv").set_index(
        "country_code"
    )
    reconstructed = 0
    for record in records:
        code = record["country"]["code"]
        row = source.loc[code]
        reconstructed += (
            record["temporal_stability"]["early_state"] == row["early_state"]
            and record["temporal_stability"]["late_state"] == row["late_state"]
            and abs(
                record["temporal_stability"]["temporal_stability_probability"]
                - row["temporal_stability_probability"]
            )
            < 1e-12
        )

    result = {
        "schema_version": "1.0",
        "status": "PASS",
        "records": len(records),
        "unsafe_claim_attempts": unsafe_attempts,
        "unsafe_claims_blocked": int(unsafe_blocked),
        "unsafe_claim_leakage_rate": float(1 - unsafe_blocked / unsafe_attempts),
        "strict_low_overlap_records": len(strict),
        "correct_transition_downgrades": int(correct_downgrades),
        "correct_transition_downgrade_rate": float(correct_downgrades / len(strict)),
        "conservative_screening_claims_allowed": int(conservative_allowed),
        "descriptive_claims_allowed": int(descriptive_allowed),
        "corrupt_evidence_attempts": corrupt_attempts,
        "corrupt_evidence_detected": int(corrupt_detected),
        "corrupt_evidence_detection_rate": float(corrupt_detected / corrupt_attempts),
        "records_reconstructed": int(reconstructed),
        "record_reconstruction_rate": float(reconstructed / len(records)),
    }
    if not (
        result["unsafe_claim_leakage_rate"] == 0
        and result["correct_transition_downgrade_rate"] == 1
        and result["corrupt_evidence_detection_rate"] == 1
        and result["record_reconstruction_rate"] == 1
        and conservative_allowed == len(strict)
        and descriptive_allowed == len(records)
    ):
        raise RuntimeError(f"Claim-gate failure injection failed: {result}")

    audit_path = ANALYSIS / "claim_gate_audit.csv"
    pd.DataFrame(audit_rows).to_csv(audit_path, index=False)
    result_path = ANALYSIS / "claim_gate_failure_injection.json"
    result_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
