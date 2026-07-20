#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


REPORT_DIR = Path("reports/infectious_innovation")
VISUAL_EVIDENCE = Path("docs/research/2026-07-21-infectious-innovation-visual-inspection.json")
STATE_TYPES = ("DOUBLE_GAP", "WASH_LEADING", "ENERGY_LEADING", "DUAL_PROTECTION")
SEQUENCE_TYPES = (
    "WASH_FIRST",
    "ENERGY_FIRST",
    "SYNCHRONOUS",
    "WASH_ONLY",
    "ENERGY_ONLY",
    "NO_DUAL_TAKEOFF",
    "ALREADY_HIGH_BOTH",
)


def require(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_identifiability(row: pd.Series, settings: dict) -> str:
    if int(row["wash_observed_years"]) < int(settings["min_observed_years"]):
        return "COVERAGE_BLOCKED"
    if int(row["energy_observed_years"]) < int(settings["min_observed_years"]):
        return "COVERAGE_BLOCKED"
    if float(row["definition_coverage"]) < float(settings["minimum_definition_coverage"]):
        return "MEASUREMENT_SENSITIVE"
    if (
        float(row["wash_start"]) >= float(settings["already_high_threshold"])
        and float(row["energy_start"]) >= float(settings["already_high_threshold"])
        and float(row["support_already_high_both"]) >= float(settings["clear_support"])
    ):
        return "ALREADY_HIGH_CEILING"
    named = {
        "WASH_FIRST": "IDENTIFIABLE_WASH_FIRST",
        "ENERGY_FIRST": "IDENTIFIABLE_ENERGY_FIRST",
        "SYNCHRONOUS": "IDENTIFIABLE_SYNCHRONOUS",
        "WASH_ONLY": "PARTIAL_WASH_ONLY",
        "ENERGY_ONLY": "PARTIAL_ENERGY_ONLY",
    }
    if row["modal_sequence_type"] in named and float(row["modal_support"]) >= float(settings["clear_support"]):
        return named[row["modal_sequence_type"]]
    if row["modal_sequence_type"] == "NO_DUAL_TAKEOFF" and float(row["modal_support"]) >= float(settings["clear_support"]):
        if pd.isna(row["wash_start"]) or pd.isna(row["energy_start"]) or pd.isna(row["wash_end"]) or pd.isna(row["energy_end"]):
            return "COVERAGE_BLOCKED"
        wash_gain = float(row["wash_end"] - row["wash_start"])
        energy_gain = float(row["energy_end"] - row["energy_start"])
        if abs(wash_gain) < float(settings["material_gain_pp"]) and abs(energy_gain) < float(settings["material_gain_pp"]):
            return "TRUE_NO_TRANSITION"
        return "GRADUAL_NONDISCRETE_TRANSITION"
    return "MEASUREMENT_SENSITIVE"


def recompute_transition_rows(states: pd.DataFrame, strata: list[str]) -> pd.DataFrame:
    observed = states.loc[states["state_status"].eq("OBSERVED")].copy()
    observed = observed.drop_duplicates(["country_code", "year"]).sort_values(["country_code", "year"])
    observed["to_state"] = observed.groupby("country_code")["modal_state"].shift(-1)
    observed["to_year"] = observed.groupby("country_code")["year"].shift(-1)
    observed = observed.loc[observed["to_year"].eq(observed["year"] + 1)].rename(
        columns={"modal_state": "from_state"}
    )
    keys = [*strata, "from_state", "to_state"]
    result = observed.groupby(keys, dropna=False).size().rename("transition_count").reset_index()
    result["transition_probability"] = result["transition_count"] / result.groupby(
        [*strata, "from_state"], dropna=False
    )["transition_count"].transform("sum")
    return result


def main() -> None:
    failures: list[str] = []
    manifest_path = REPORT_DIR / "innovation_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    config_path = Path(manifest["config_path"])
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    start_year = int(config["analysis"]["start_year"])
    end_year = int(config["analysis"]["end_year"])

    require(manifest["status"] == "PASS_INNOVATION_COMPUTATION", "innovation manifest is not PASS", failures)
    require(all(manifest.get("completion_gates", {}).values()), "one or more innovation completion gates failed", failures)
    require(sha256(config_path) == manifest["config_sha256"], "innovation config hash changed", failures)
    advanced_panel_path = Path(manifest["advanced_panel_path"])
    advanced_manifest_path = Path(manifest["advanced_manifest_path"])
    require(advanced_panel_path.exists() and sha256(advanced_panel_path) == manifest["advanced_panel_sha256"], "advanced panel hash changed", failures)
    require(advanced_manifest_path.exists() and sha256(advanced_manifest_path) == manifest["advanced_manifest_sha256"], "advanced manifest hash changed", failures)
    if advanced_panel_path.exists():
        require(len(pd.read_csv(advanced_panel_path)) == int(manifest["advanced_panel_rows"]), "advanced panel row count changed", failures)

    definitions = pd.read_csv(REPORT_DIR / "sequence_definition_grid.csv")
    sequences = pd.read_csv(REPORT_DIR / "transition_identifiability.csv")
    expected_grid = (
        len(config["analysis"]["transition_identifiability"]["wash_versions"])
        * len(config["analysis"]["transition_identifiability"]["composite_modes"])
        * len(config["analysis"]["transition_identifiability"]["gain_thresholds"])
        * len(config["analysis"]["transition_identifiability"]["rolling_windows"])
    )
    grid_sizes = definitions.groupby("country_code").size()
    require(grid_sizes.eq(expected_grid).all(), "sequence definition grid is incomplete", failures)
    require(sequences["country_code"].nunique() == int(manifest["countries"]), "sequence country coverage differs from manifest", failures)
    observed_definitions = definitions.loc[definitions["definition_status"].eq("OBSERVED")]
    counts = observed_definitions.groupby(["country_code", "sequence_type"]).size().unstack(fill_value=0)
    sequence_index = sequences.set_index("country_code")
    for code, row in sequence_index.iterrows():
        total = int(row["sequence_definitions"])
        require(total == int(counts.loc[code].sum()) if code in counts.index else total == 0, f"sequence observed count mismatch for {code}", failures)
        supports = []
        for sequence in SEQUENCE_TYPES:
            expected = (int(counts.loc[code].get(sequence, 0)) / total) if total else 0.0
            observed = float(row[f"support_{sequence.lower()}"])
            require(np.isclose(expected, observed), f"sequence support mismatch for {code}/{sequence}", failures)
            supports.append(observed)
        require(np.isclose(sum(supports), 1.0 if total else 0.0), f"sequence support sum mismatch for {code}", failures)
        require(np.isclose(float(row["definition_coverage"]), total / expected_grid), f"definition coverage mismatch for {code}", failures)
        expected_status = local_identifiability(row, config["analysis"]["transition_identifiability"])
        require(row["identifiability_status"] == expected_status, f"identifiability status mismatch for {code}", failures)

    state_grid = pd.read_csv(REPORT_DIR / "multistate_definition_grid.csv")
    state_panel = pd.read_csv(REPORT_DIR / "multistate_country_year.csv")
    expected_state_grid = (
        len(config["analysis"]["transition_identifiability"]["wash_versions"])
        * len(config["analysis"]["transition_identifiability"]["composite_modes"])
        * len(config["analysis"]["multistate"]["access_thresholds"])
        * len(config["analysis"]["multistate"]["uncertainty_scales"])
    )
    require(state_grid.groupby(["country_code", "year"]).size().eq(expected_state_grid).all(), "multistate grid is incomplete", failures)
    probabilities = [f"p_{state.lower()}" for state in STATE_TYPES]
    observed_grid = state_grid["state_status"].eq("OBSERVED")
    require(np.allclose(state_grid.loc[observed_grid, probabilities].sum(axis=1), 1.0), "fuzzy membership does not sum to one", failures)
    support_columns = [f"support_{state.lower()}" for state in STATE_TYPES]
    observed_panel = state_panel["state_definitions_observed"].gt(0)
    require(np.allclose(state_panel.loc[observed_panel, support_columns].sum(axis=1), 1.0), "state model support does not sum to one", failures)
    require(len(state_panel) == int(manifest["multistate_country_years"]), "multistate country-year count differs from manifest", failures)

    endpoints = pd.read_csv(REPORT_DIR / "multistate_endpoint_paths.csv")
    require(endpoints["country_code"].nunique() == int(manifest["countries"]), "endpoint paths omit countries", failures)
    require(endpoints["path_status"].value_counts().to_dict() == manifest["endpoint_path_status_counts"], "endpoint status counts differ from manifest", failures)
    strata_coverage = pd.read_csv(REPORT_DIR / "multistate_transition_strata_coverage.csv").set_index("stratum_type")
    require(set(strata_coverage.index) == {"global", "region", "income"}, "strata coverage inventory is incomplete", failures)
    require(int(strata_coverage.loc["global", "countries_with_stratum"]) == int(manifest["countries"]), "global transition coverage is incomplete", failures)
    require(strata_coverage.loc["region", "coverage_status"] == "PARTIAL_METADATA_COVERAGE", "partial region metadata is not disclosed", failures)
    require(strata_coverage.loc["income", "coverage_status"] == "PARTIAL_METADATA_COVERAGE", "partial income metadata is not disclosed", failures)

    transition_rows = pd.read_csv(REPORT_DIR / "multistate_transition_matrices.csv")
    state_with_metadata = state_panel.merge(
        endpoints[["country_code", "region_name", "income_level"]], on="country_code", how="left"
    )
    recomputed_frames = []
    global_rows = recompute_transition_rows(state_panel, [])
    global_rows["stratum_type"] = "global"
    global_rows["stratum_value"] = "all"
    recomputed_frames.append(global_rows)
    for column, label in [("region_name", "region"), ("income_level", "income")]:
        part = recompute_transition_rows(state_with_metadata.dropna(subset=[column]), [column]).rename(
            columns={column: "stratum_value"}
        )
        part["stratum_type"] = label
        recomputed_frames.append(part)
    recomputed_transitions = pd.concat(recomputed_frames, ignore_index=True)
    transition_keys = ["stratum_type", "stratum_value", "from_state", "to_state"]
    compared = transition_rows.merge(
        recomputed_transitions,
        on=transition_keys,
        how="outer",
        suffixes=("_reported", "_recomputed"),
        indicator=True,
    )
    require(compared["_merge"].eq("both").all(), "transition matrix keys do not independently recompute", failures)
    require(compared["transition_count_reported"].eq(compared["transition_count_recomputed"]).all(), "transition counts do not independently recompute", failures)
    require(np.allclose(compared["transition_probability_reported"], compared["transition_probability_recomputed"]), "transition probabilities do not independently recompute", failures)

    models = pd.read_csv(REPORT_DIR / "complementarity_model_comparison.csv").set_index("model")
    predictions = pd.read_csv(REPORT_DIR / "complementarity_oof_predictions.csv")
    for model in models.index:
        residual = predictions[f"residual_{model}"].to_numpy(dtype=float)
        outcome = predictions["under5_death_rate_per_100k_annual_change"].to_numpy(dtype=float)
        prediction = predictions[f"prediction_{model}"].to_numpy(dtype=float)
        require(np.allclose(residual, outcome - prediction), f"OOF residuals do not recompute for {model}", failures)
        require(np.isclose(np.sqrt(np.mean(np.square(residual))), float(models.loc[model, "oof_rmse"])), f"OOF RMSE does not recompute for {model}", failures)
    settings = config["analysis"]["complementarity"]
    additive_rmse = float(models.loc["additive", "oof_rmse"])
    groups = predictions["country_code"].astype(str).to_numpy()
    unique_groups = np.unique(groups)
    rng = np.random.default_rng(int(settings["random_seed"]))
    for model in ["interaction", "bottleneck", "two_dimensional_smooth"]:
        differences = []
        additive_residual = predictions["residual_additive"].to_numpy(dtype=float)
        candidate_residual = predictions[f"residual_{model}"].to_numpy(dtype=float)
        for _ in range(int(settings["bootstrap_replicates"])):
            sampled_groups = rng.choice(unique_groups, size=len(unique_groups), replace=True)
            indices = np.concatenate([np.flatnonzero(groups == group) for group in sampled_groups])
            differences.append(
                float(
                    np.sqrt(np.mean(np.square(additive_residual[indices])))
                    - np.sqrt(np.mean(np.square(candidate_residual[indices])))
                )
            )
        probability = float(np.mean(np.asarray(differences) > 0))
        relative = (additive_rmse - float(models.loc[model, "oof_rmse"])) / additive_rmse
        require(np.isclose(probability, float(models.loc[model, "bootstrap_probability_improvement"])), f"bootstrap support does not recompute for {model}", failures)
        supported = relative >= float(settings["minimum_relative_rmse_improvement"]) and probability >= float(settings["minimum_bootstrap_support"])
        require(models.loc[model, "support_status"].startswith("SUPPORT_") == supported, f"support gate mismatch for {model}", failures)
    require(models["claim_boundary"].str.contains("no causal", case=False).all(), "complementarity claim boundary is missing", failures)

    registry = pd.read_csv(REPORT_DIR / "jmp_source_registry.csv")
    for _, source in registry.iterrows():
        path = Path(source["path"])
        require(path.exists(), f"JMP source is missing: {path}", failures)
        if path.exists():
            require(path.stat().st_size == int(source["bytes"]), f"JMP source byte count changed: {path}", failures)
            require(sha256(path) == source["sha256"], f"JMP source hash changed: {path}", failures)
    world_path = Path(registry.loc[registry["source_id"].eq("JMP_WORLD_HOUSEHOLD"), "path"].iloc[0])
    panel = pd.read_csv(advanced_panel_path).drop_duplicates(["country_code", "year"])
    direct_sources = {
        "safely_managed_water": ("wat", "wat_sm_t", "safely_managed_drinking_water"),
        "safely_managed_sanitation": ("san", "san_sm_t", "safely_managed_sanitation"),
    }
    reconciliation = pd.read_csv(REPORT_DIR / "jmp_wdi_reconciliation.csv").set_index("measure")
    for measure, (sheet, jmp_column, wdi_column) in direct_sources.items():
        raw = pd.read_excel(world_path, sheet_name=sheet, usecols=["iso3", "year2", jmp_column]).rename(
            columns={"iso3": "country_code", "year2": "year", jmp_column: "jmp_value"}
        )
        raw["year"] = pd.to_numeric(raw["year"], errors="coerce")
        raw["jmp_value"] = pd.to_numeric(raw["jmp_value"], errors="coerce")
        raw = raw.dropna().drop_duplicates(["country_code", "year"])
        paired = panel[["country_code", "year", wdi_column]].merge(raw, on=["country_code", "year"]).dropna()
        difference = (paired[wdi_column] - paired["jmp_value"]).abs()
        require(len(paired) == int(reconciliation.loc[measure, "paired_country_years"]), f"JMP paired rows do not recompute for {measure}", failures)
        require(np.isclose(difference.mean(), float(reconciliation.loc[measure, "mean_absolute_difference_pp"]), atol=1e-12), f"JMP MAE does not recompute for {measure}", failures)
    require(reconciliation["quality_validation_status"].eq("PASS_WDI_JMP_RECONCILIATION").all(), "JMP reconciliation did not pass", failures)
    normalized_jmp = pd.read_csv("data/processed/infectious_innovation/jmp_service_quality_country_year.csv")
    require(len(normalized_jmp) == int(manifest["jmp_normalized_rows"]), "normalized JMP row count differs from manifest", failures)
    require(
        [int(normalized_jmp["year"].min()), int(normalized_jmp["year"].max())]
        == manifest["jmp_normalized_year_range"],
        "normalized JMP year range differs from manifest",
        failures,
    )
    require(normalized_jmp["year"].gt(end_year).any(), "normalized JMP source was truncated to the analysis window", failures)

    inequalities = pd.read_csv(REPORT_DIR / "stable_core_jmp_inequalities.csv")
    expected_gap = np.where(
        inequalities["varname"].eq("s_od"),
        inequalities["q1_percent"] - inequalities["q5_percent"],
        inequalities["q5_percent"] - inequalities["q1_percent"],
    )
    require(np.allclose(expected_gap, inequalities["disadvantage_gap_pp"]), "JMP wealth disadvantage gaps do not recompute", failures)
    require(inequalities["infection_linkage_status"].eq("BLOCKED_CHILD_OUTCOME_MICRODATA_NOT_IN_JMP_WORKBOOK").all(), "infection linkage blocker is missing", failures)
    require(set(inequalities["country_code"]) == set(manifest["stable_core_countries"]), "stable-core JMP countries differ from manifest", failures)

    readiness = pd.read_csv(REPORT_DIR / "extension_readiness.csv")
    require(len(readiness) == 5 and readiness["status"].str.startswith("BLOCKED_").all(), "extension blockers are incomplete", failures)
    for column in ["estimand", "required_inputs", "falsification", "stop_rule", "paper_scope"]:
        require(readiness[column].notna().all() and readiness[column].astype(str).str.len().gt(20).all(), f"extension {column} is underspecified", failures)
    protocols = [
        "docs/research/2026-07-21-infectious-innovation-protocol.md",
        "docs/research/2026-07-21-india-target-trial-protocol.md",
        "docs/research/2026-07-21-randomized-sequence-cluster-trial-protocol.md",
        "docs/research/2026-07-21-climate-and-cross-scale-extension-protocol.md",
        "docs/research/2026-07-21-jmp-source-audit.md",
    ]
    for protocol in protocols:
        require(Path(protocol).exists() and Path(protocol).stat().st_size > 500, f"protocol is missing or incomplete: {protocol}", failures)

    evidence = pd.read_csv(REPORT_DIR / "integrated_evidence_states.csv")
    priority = pd.read_csv(REPORT_DIR / "research_priority_voi.csv")
    require(len(evidence) == len(priority), "VOI rows do not cover the evidence table", failures)
    require(evidence["ranking_boundary"].eq("RESEARCH_PRIORITY_NOT_COUNTRY_PERFORMANCE").all(), "VOI ranking boundary is missing", failures)
    require(evidence["voi_score"].between(0, 100).all(), "VOI score is outside 0-100", failures)
    require(evidence["outcome_quality_status"].eq("WHO_GHE_MODELLED_OR_OBSERVED_MIX_UNRESOLVED").all(), "GHE outcome-quality limitation is missing", failures)
    require(evidence["energy_measurement_status"].str.startswith("BLOCKED_").all(), "energy service-quality blocker is missing", failures)
    require(evidence["evidence_state"].value_counts().to_dict() == manifest["evidence_state_counts"], "evidence-state counts differ from manifest", failures)
    domain_keys = ["measurement=", "temporal=", "peer=", "selection=", "sequence=", "service=", "micro=", "policy="]
    for key in domain_keys:
        require(evidence["evidence_domain_summary"].str.contains(key, regex=False).all(), f"evidence domain summary omits {key}", failures)
    require(~evidence["evidence_domain_summary"].str.contains("peer=nan", regex=False).any(), "missing peer coverage is encoded as nan", failures)
    require(evidence["evidence_limiting_domains"].notna().all(), "evidence limiting-domain audit is incomplete", failures)
    peer_missing = evidence["peer_benchmark_status"].isna()
    require(
        evidence.loc[peer_missing, "evidence_domain_summary"].str.contains("peer=BLOCKED_PEER_COVERAGE", regex=False).all()
        and evidence.loc[peer_missing, "evidence_limiting_domains"].str.contains("peer").all(),
        "missing peer coverage is not explicit in the domain audit",
        failures,
    )
    policy_blocked = evidence["policy_claim_status"].str.startswith("BLOCKED_", na=False) & evidence["screen_eligible"].fillna(False)
    require(
        evidence.loc[policy_blocked, "evidence_limiting_domains"].str.contains("policy").all(),
        "blocked policy diagnostics do not enter limiting domains",
        failures,
    )

    for csv_path in REPORT_DIR.glob("*.csv"):
        frame = pd.read_csv(csv_path)
        require("requested_start_year" in frame and "requested_end_year" in frame, f"{csv_path.name} lacks requested-period columns", failures)
        if len(frame):
            require(frame["requested_start_year"].eq(start_year).all(), f"{csv_path.name} start year is inconsistent", failures)
            require(frame["requested_end_year"].eq(end_year).all(), f"{csv_path.name} end year is inconsistent", failures)

    require(VISUAL_EVIDENCE.exists(), "visual-inspection evidence is missing", failures)
    visual = json.loads(VISUAL_EVIDENCE.read_text(encoding="utf-8")) if VISUAL_EVIDENCE.exists() else {}
    require(visual.get("status") == "PASS_VISUAL_INSPECTION", "visual inspection did not pass", failures)
    recorded_hashes = {item["path"]: item["sha256"] for item in visual.get("figures", [])}
    for figure in manifest["figures"]:
        figure_path = Path(figure)
        require(figure_path.exists() and figure_path.stat().st_size > 10_000, f"figure missing or too small: {figure}", failures)
        if figure_path.exists():
            require(recorded_hashes.get(figure) == sha256(figure_path), f"visual evidence hash is stale for {figure}", failures)
    require((REPORT_DIR / "INNOVATION_RUN_REPORT.md").exists(), "innovation run report is missing", failures)
    require((REPORT_DIR / "INNOVATION_MANUSCRIPT_DRAFT.md").exists(), "innovation manuscript draft is missing", failures)
    manuscript = (REPORT_DIR / "INNOVATION_MANUSCRIPT_DRAFT.md").read_text(encoding="utf-8")
    run_report = (REPORT_DIR / "INNOVATION_RUN_REPORT.md").read_text(encoding="utf-8")
    require(f"Requested analysis period:** `{start_year}-{end_year}`" in run_report, "run report omits the requested analysis period", failures)
    require("All estimands were descriptive" in manuscript, "manuscript descriptive boundary is missing", failures)
    require("BLOCKED_*" not in manuscript or "not analyses in this paper" in manuscript, "manuscript blocker context is unclear", failures)

    advanced_verify = subprocess.run(
        [sys.executable, "scripts/verify_infectious_advanced.py"],
        text=True,
        capture_output=True,
        check=False,
    )
    require(advanced_verify.returncode == 0, f"advanced verifier failed: {advanced_verify.stdout[-800:]} {advanced_verify.stderr[-400:]}", failures)

    if failures:
        print(json.dumps({"status": "FAIL", "failures": failures}, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    print(
        json.dumps(
            {
                "status": "PASS",
                "countries": int(manifest["countries"]),
                "sequence_definitions_per_country": expected_grid,
                "multistate_definitions_per_country_year": expected_state_grid,
                "identifiability_states": manifest["identifiability_status_counts"],
                "endpoint_states": manifest["endpoint_path_status_counts"],
                "stratified_metadata_countries": int(strata_coverage.loc["region", "countries_with_stratum"]),
                "complementarity_support": models["support_status"].to_dict(),
                "jmp_inequality_rows": len(inequalities),
                "extension_blockers": readiness.set_index("extension_id")["status"].to_dict(),
                "visual_inspection": visual.get("status"),
                "advanced_verifier": "PASS",
                "full_test_suite": "covered by advanced verifier",
                "claim_boundary": manifest["claim_boundary"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
