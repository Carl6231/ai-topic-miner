"""Build and validate the v14 machine-readable country evidence states."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
from jsonschema import Draft202012Validator, FormatChecker


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT))

from scripts.phase22_validate_protocol import validate_protocol  # noqa: E402
from scripts.phase23_certainty_stability_analysis import probability_column  # noqa: E402
from topic_miner.advanced_methods import JOINT_STATE_ORDER  # noqa: E402
from topic_miner.evidence_state import (  # noqa: E402
    build_claim_gate,
    internal_consistency_errors,
)


PACKAGE = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
ANALYSIS = PACKAGE / "analysis"
PROTOCOL_PATH = PACKAGE / "protocol/statistical_analysis_protocol.json"
SCHEMA_PATH = PROJECT / "schemas/v14_evidence_state.schema.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def nullable_integer(value: object) -> int | None:
    return None if pd.isna(value) else int(value)


def window_record(row: pd.Series, protocol: dict) -> dict[str, object]:
    probabilities = {
        state: float(row[probability_column(state)]) for state in JOINT_STATE_ORDER
    }
    return {
        "start_year": int(row["start_year"]),
        "end_year": int(row["end_year"]),
        "deterministic_joint_state": str(row["deterministic_joint_state"]),
        "membership": {
            "replicates": int(protocol["membership_bootstrap"]["replicates"]),
            "block_length": int(protocol["membership_bootstrap"]["block_length"]),
            "assigned_state_probability": float(row["assigned_state_probability"]),
            "modal_state": str(row["modal_joint_state"]),
            "modal_state_probability": float(row["modal_state_probability"]),
            "modal_state_agreement": bool(row["modal_state_agreement"]),
            "normalized_entropy": float(row["normalized_entropy"]),
            "high_certainty": bool(row["high_certainty"]),
            "joint_state_probabilities": probabilities,
        },
        "carbon": {
            "state": str(row["co2_state"]),
            "model": str(row["co2_model"]),
            "breakpoint_year": nullable_integer(row["co2_breakpoint_year"]),
            "fitted_fraction_change": float(row["co2_fitted_fraction_change"]),
        },
        "energy": {
            "state": str(row["energy_state"]),
            "model": str(row["energy_model"]),
            "breakpoint_year": nullable_integer(row["energy_breakpoint_year"]),
            "fitted_fraction_change": float(row["energy_fitted_fraction_change"]),
        },
        "child_survival": {
            "fitted_fraction_change": float(row["under5_fitted_fraction_change"]),
            "improved_in_window": bool(row["under5_improved_in_window"]),
        },
    }


def build_records() -> tuple[list[dict[str, object]], dict[str, object]]:
    lock = validate_protocol()
    protocol = json.loads(PROTOCOL_PATH.read_text())
    simulation_gate = json.loads((ANALYSIS / "simulation_gate.json").read_text())
    window = pd.read_csv(ANALYSIS / "window_state_membership.csv")
    country = pd.read_csv(ANALYSIS / "country_certainty_stability.csv")
    window_index = window.set_index(["country_code", "window"])
    analysis_manifest_path = ANALYSIS / "analysis_manifest.json"
    simulation_gate_path = ANALYSIS / "simulation_gate.json"
    common_provenance = {
        "protocol_sha256": lock["protocol_sha256"],
        "input_hashes": {
            item["path"]: item["sha256"] for item in protocol["inputs"].values()
        },
        "analysis_manifest_sha256": sha256(analysis_manifest_path),
        "simulation_gate_sha256": sha256(simulation_gate_path),
        "repository_url": "https://github.com/Carl6231/ai-topic-miner",
        "sources": [
            {
                "indicator_id": "SH.DYN.MORT",
                "provider": "World Bank World Development Indicators",
                "url": "https://data.worldbank.org/indicator/SH.DYN.MORT",
                "unit": "deaths per 1,000 live births",
                "role": "cohort_and_context",
            },
            {
                "indicator_id": "EN.GHG.CO2.PC.CE.AR5",
                "provider": "World Bank World Development Indicators",
                "url": "https://data.worldbank.org/indicator/EN.GHG.CO2.PC.CE.AR5",
                "unit": "tonnes CO2 equivalent per capita excluding land-use change",
                "role": "primary_state_dimension",
            },
            {
                "indicator_id": "EG.USE.PCAP.KG.OE",
                "provider": "World Bank World Development Indicators",
                "url": "https://data.worldbank.org/indicator/EG.USE.PCAP.KG.OE",
                "unit": "kg of oil equivalent per capita",
                "role": "primary_state_dimension",
            },
        ],
        "generated_date": "2026-07-18",
    }
    records = []
    for row in country.sort_values("country_code").itertuples():
        code = str(row.country_code)
        windows = {
            name: window_record(window_index.loc[(code, name)], protocol)
            for name in ["full", "early", "late"]
        }
        gate = build_claim_gate(str(row.evidence_category), simulation_gate)
        records.append(
            {
                "schema_version": "v14-evidence-state-v1",
                "record_id": f"v14:{code}:1990-2023",
                "country": {
                    "code": code,
                    "name": str(row.country_name),
                    "region": str(row.region),
                    "income_group": str(row.income_group),
                },
                "study_context": {
                    "analysis_type": "descriptive_ecological_country_screen",
                    "cohort_definition": (
                        "Complete positive annual under-five mortality, per-capita carbon and per-capita energy data "
                        "from 1990 through 2023, with under-five mortality lower in 2023 than 1990."
                    ),
                    "overall_child_survival_gain": True,
                    "primary_question": (
                        "Does high within-window certainty of a paired carbon-energy state imply high stability "
                        "of that state between 1990-2006 and 2007-2023?"
                    ),
                },
                "windows": windows,
                "temporal_stability": {
                    "early_state": str(row.early_state),
                    "late_state": str(row.late_state),
                    "hard_state_stable": bool(row.hard_state_stable),
                    "temporal_stability_probability": float(
                        row.temporal_stability_probability
                    ),
                    "evidence_category": str(row.evidence_category),
                    "interpretation": gate["required_phrasing"],
                },
                "claim_gate": gate,
                "provenance": common_provenance,
            }
        )
    return records, simulation_gate


def main() -> None:
    records, simulation_gate = build_records()
    schema = json.loads(SCHEMA_PATH.read_text())
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    validation_errors = []
    consistency_errors = []
    for record in records:
        for error in validator.iter_errors(record):
            validation_errors.append(
                {"record_id": record["record_id"], "error": error.message}
            )
        for error in internal_consistency_errors(record):
            consistency_errors.append(
                {"record_id": record["record_id"], "error": error}
            )
    if validation_errors or consistency_errors:
        raise RuntimeError(
            f"Evidence-state validation failed: schema={validation_errors[:3]}, internal={consistency_errors[:3]}"
        )

    jsonl_path = ANALYSIS / "evidence_state_records.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(
                json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                + "\n"
            )
    index_rows = []
    for record in records:
        early = record["windows"]["early"]
        late = record["windows"]["late"]
        temporal = record["temporal_stability"]
        gate = record["claim_gate"]
        index_rows.append(
            {
                "record_id": record["record_id"],
                "country_code": record["country"]["code"],
                "country_name": record["country"]["name"],
                "full_state": record["windows"]["full"]["deterministic_joint_state"],
                "early_state": early["deterministic_joint_state"],
                "early_certainty": early["membership"]["assigned_state_probability"],
                "late_state": late["deterministic_joint_state"],
                "late_certainty": late["membership"]["assigned_state_probability"],
                "temporal_stability_probability": temporal[
                    "temporal_stability_probability"
                ],
                "evidence_category": temporal["evidence_category"],
                "claim_ceiling": gate["claim_ceiling"],
                "transition_language": gate["transition_language"],
            }
        )
    index = pd.DataFrame(index_rows)
    index_path = ANALYSIS / "evidence_state_index.csv"
    index.to_csv(index_path, index=False)

    source_country = pd.read_csv(ANALYSIS / "country_certainty_stability.csv")
    reconstructed = index.merge(
        source_country[
            [
                "country_code",
                "early_state",
                "late_state",
                "temporal_stability_probability",
                "evidence_category",
            ]
        ],
        on="country_code",
        suffixes=("", "_source"),
        validate="one_to_one",
    )
    reconstruction_ok = (
        (reconstructed["early_state"] == reconstructed["early_state_source"])
        & (reconstructed["late_state"] == reconstructed["late_state_source"])
        & (
            (
                reconstructed["temporal_stability_probability"]
                - reconstructed["temporal_stability_probability_source"]
            ).abs()
            < 1e-12
        )
        & (
            reconstructed["evidence_category"]
            == reconstructed["evidence_category_source"]
        )
    )
    if not reconstruction_ok.all():
        raise RuntimeError("Evidence-state index does not reconstruct source analysis")

    manifest = {
        "schema_version": "1.0",
        "status": "PASS",
        "record_count": len(records),
        "schema_valid_records": len(records),
        "internally_consistent_records": len(records),
        "reconstructed_records": int(reconstruction_ok.sum()),
        "simulation_performance_status": simulation_gate["overall_status"],
        "transition_language": "EXPLORATORY",
        "category_counts": index["evidence_category"].value_counts().to_dict(),
        "claim_ceiling_counts": index["claim_ceiling"].value_counts().to_dict(),
        "output_hashes": {
            jsonl_path.name: sha256(jsonl_path),
            index_path.name: sha256(index_path),
            SCHEMA_PATH.name: sha256(SCHEMA_PATH),
        },
    }
    manifest_path = ANALYSIS / "evidence_state_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            {
                "status": "PASS",
                "records": len(records),
                "schema_valid": len(records),
                "internally_consistent": len(records),
                "reconstructed": int(reconstruction_ok.sum()),
                "transition_language": "EXPLORATORY",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
