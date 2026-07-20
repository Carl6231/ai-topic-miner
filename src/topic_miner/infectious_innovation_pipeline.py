from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from topic_miner.config import load_yaml
from topic_miner.infectious_advanced import add_service_composites, classify_sequence, detect_takeoff_year
from topic_miner.infectious_innovation import (
    SEQUENCE_TYPES,
    STATE_TYPES,
    classify_identifiability,
    complementarity_cross_validation,
    evidence_domain_audit,
    evidence_state,
    fuzzy_infrastructure_states,
    research_priority,
    sequence_support,
    transition_matrix,
)
from topic_miner.io import write_csv, write_json
from topic_miner.sources.jmp import (
    JMPError,
    download_workbook,
    read_inequality_summary,
    read_world_household,
)


ADVANCED_PANEL_PATH = Path("data/processed/infectious_advanced/advanced_country_year_panel.csv")
ADVANCED_MANIFEST_PATH = Path("reports/infectious_advanced/advanced_manifest.json")
SPECIFICATION_PATH = Path("reports/infectious_advanced/specification_results.csv")
STABILITY_PATH = Path("reports/infectious_advanced/stability_consensus.csv")
TEMPORAL_PATH = Path("reports/infectious_advanced/discovery_validation.csv")
PEER_PATH = Path("reports/infectious_advanced/peer_benchmark.csv")
PROPENSITY_PATH = Path("reports/infectious_advanced/inclusion_propensity.csv")
POLICY_PATH = Path("reports/infectious_advanced/policy_event_diagnostics.csv")
RAW_DIR = Path("data/raw/infectious_innovation/jmp")
PROCESSED_DIR = Path("data/processed/infectious_innovation")
REPORT_DIR = Path("reports/infectious_innovation")
FIGURE_DIR = REPORT_DIR / "figures"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_frame(path: Path, frame: pd.DataFrame, start_year: int, end_year: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    output = frame.copy()
    if "requested_start_year" not in output:
        output["requested_start_year"] = int(start_year)
    if "requested_end_year" not in output:
        output["requested_end_year"] = int(end_year)
    write_csv(path, output)


def _wash_versions() -> dict[str, list[str]]:
    return {
        "safely_managed": ["safely_managed_drinking_water", "safely_managed_sanitation"],
        "at_least_basic": ["basic_drinking_water", "basic_sanitation"],
    }


def _endpoint_median(group: pd.DataFrame, column: str, years: tuple[int, int]) -> float:
    values = pd.to_numeric(group.loc[group["year"].between(*years), column], errors="coerce").dropna()
    return float(values.median()) if len(values) else np.nan


def _sequence_definitions(panel: pd.DataFrame, config: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    settings = config["analysis"]["transition_identifiability"]
    exposure = panel.drop_duplicates(["country_code", "year"]).copy()
    energy_columns = ["clean_cooking_access", "electricity_access"]
    rows: list[dict[str, Any]] = []
    for wash_version, wash_columns in _wash_versions().items():
        if wash_version not in settings["wash_versions"]:
            continue
        for mode in settings["composite_modes"]:
            composite = add_service_composites(exposure, wash_columns, energy_columns, mode)
            for country_code, group in composite.groupby("country_code", sort=True):
                group = group.sort_values("year")
                wash_years = int(group["wash_access_spec"].notna().sum())
                energy_years = int(group["household_energy_access_spec"].notna().sum())
                wash_start = _endpoint_median(group, "wash_access_spec", (2000, 2002))
                energy_start = _endpoint_median(group, "household_energy_access_spec", (2000, 2002))
                wash_end = _endpoint_median(group, "wash_access_spec", (2019, 2021))
                energy_end = _endpoint_median(group, "household_energy_access_spec", (2019, 2021))
                group_indexed = group.set_index("year")
                for gain in settings["gain_thresholds"]:
                    for rolling in settings["rolling_windows"]:
                        usable = wash_years >= int(settings["min_observed_years"]) and energy_years >= int(
                            settings["min_observed_years"]
                        )
                        if usable:
                            wash_takeoff = detect_takeoff_year(
                                group_indexed["wash_access_spec"], float(gain), int(rolling)
                            )
                            energy_takeoff = detect_takeoff_year(
                                group_indexed["household_energy_access_spec"], float(gain), int(rolling)
                            )
                            sequence_type = classify_sequence(
                                wash_takeoff,
                                energy_takeoff,
                                None if pd.isna(wash_start) else wash_start,
                                None if pd.isna(energy_start) else energy_start,
                                int(settings["synchrony_years"]),
                                float(settings["already_high_threshold"]),
                            )
                            definition_status = "OBSERVED"
                        else:
                            wash_takeoff = energy_takeoff = None
                            sequence_type = None
                            definition_status = "BLOCKED_COVERAGE"
                        rows.append(
                            {
                                "country_code": country_code,
                                "wash_version": wash_version,
                                "composite_mode": mode,
                                "gain_threshold_pp": float(gain),
                                "rolling_years": int(rolling),
                                "wash_observed_years": wash_years,
                                "energy_observed_years": energy_years,
                                "wash_start": wash_start,
                                "wash_end": wash_end,
                                "energy_start": energy_start,
                                "energy_end": energy_end,
                                "wash_takeoff_year": wash_takeoff,
                                "energy_takeoff_year": energy_takeoff,
                                "sequence_type": sequence_type,
                                "definition_status": definition_status,
                            }
                        )
    definitions = pd.DataFrame(rows)
    observed = definitions.loc[definitions["definition_status"].eq("OBSERVED")].copy()
    support = sequence_support(observed) if len(observed) else pd.DataFrame()
    inventory = definitions.groupby("country_code").agg(
        sequence_definitions_expected=("definition_status", "size"),
        wash_observed_years=("wash_observed_years", "max"),
        energy_observed_years=("energy_observed_years", "max"),
        wash_start=("wash_start", "median"),
        wash_end=("wash_end", "median"),
        energy_start=("energy_start", "median"),
        energy_end=("energy_end", "median"),
    ).reset_index()
    if support.empty:
        support = inventory[["country_code"]].copy()
        support["sequence_definitions"] = 0
        support["modal_sequence_type"] = None
        support["modal_support"] = 0.0
        support["sequence_entropy"] = np.nan
        support["model_support_interpretation"] = "EMPIRICAL_MODEL_SUPPORT_NOT_POSTERIOR_PROBABILITY"
        for sequence in SEQUENCE_TYPES:
            support[f"support_{sequence.lower()}"] = 0.0
    summary = inventory.merge(support, on="country_code", how="left")
    summary["sequence_definitions"] = summary["sequence_definitions"].fillna(0).astype(int)
    for sequence in SEQUENCE_TYPES:
        column = f"support_{sequence.lower()}"
        summary[column] = summary[column].fillna(0.0)
    summary["definition_coverage"] = (
        summary["sequence_definitions"] / summary["sequence_definitions_expected"]
    )
    summary["identifiability_status"] = summary.apply(
        lambda row: classify_identifiability(
            row,
            min_observed_years=int(settings["min_observed_years"]),
            already_high_threshold=float(settings["already_high_threshold"]),
            clear_support=float(settings["clear_support"]),
            material_gain_pp=float(settings["material_gain_pp"]),
            minimum_definition_coverage=float(settings["minimum_definition_coverage"]),
        ),
        axis=1,
    )
    return definitions, summary


def _multistate(panel: pd.DataFrame, config: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    transition = config["analysis"]["transition_identifiability"]
    settings = config["analysis"]["multistate"]
    exposure = panel.drop_duplicates(["country_code", "year"]).copy()
    definitions: list[pd.DataFrame] = []
    for wash_version, wash_columns in _wash_versions().items():
        if wash_version not in transition["wash_versions"]:
            continue
        for mode in transition["composite_modes"]:
            composite = add_service_composites(
                exposure, wash_columns, ["clean_cooking_access", "electricity_access"], mode
            ).rename(
                columns={
                    "wash_access_spec": "state_wash_access",
                    "household_energy_access_spec": "state_energy_access",
                }
            )
            for threshold in settings["access_thresholds"]:
                for scale in settings["uncertainty_scales"]:
                    states = fuzzy_infrastructure_states(
                        composite,
                        threshold=float(threshold),
                        scale=float(scale),
                        wash_column="state_wash_access",
                        energy_column="state_energy_access",
                    )
                    keep = states[
                        [
                            "country_code",
                            "year",
                            "modal_state",
                            "state_status",
                            "p_double_gap",
                            "p_wash_leading",
                            "p_energy_leading",
                            "p_dual_protection",
                        ]
                    ].copy()
                    keep["wash_version"] = wash_version
                    keep["composite_mode"] = mode
                    keep["access_threshold"] = float(threshold)
                    keep["uncertainty_scale"] = float(scale)
                    definitions.append(keep)
    raw = pd.concat(definitions, ignore_index=True)
    expected = int(
        len(transition["wash_versions"])
        * len(transition["composite_modes"])
        * len(settings["access_thresholds"])
        * len(settings["uncertainty_scales"])
    )
    rows: list[dict[str, Any]] = []
    for (country_code, year), group in raw.groupby(["country_code", "year"], sort=True):
        observed = group.loc[group["state_status"].eq("OBSERVED")]
        count = int(len(observed))
        row: dict[str, Any] = {
            "country_code": country_code,
            "year": int(year),
            "state_definitions_observed": count,
            "state_definitions_expected": expected,
            "state_definition_coverage": count / expected,
        }
        if count:
            supports = observed["modal_state"].value_counts(normalize=True)
            for state in STATE_TYPES:
                row[f"support_{state.lower()}"] = float(supports.get(state, 0.0))
                row[f"mean_p_{state.lower()}"] = float(observed[f"p_{state.lower()}"].mean())
            modal = max(STATE_TYPES, key=lambda state: (row[f"support_{state.lower()}"], -STATE_TYPES.index(state)))
            probabilities = np.asarray([row[f"support_{state.lower()}"] for state in STATE_TYPES])
            nonzero = probabilities[probabilities > 0]
            row["modal_state"] = modal
            row["state_support"] = row[f"support_{modal.lower()}"]
            row["state_entropy"] = float(-(nonzero * np.log(nonzero)).sum() / math.log(len(STATE_TYPES)))
            row["state_status"] = (
                "OBSERVED"
                if count / expected >= float(settings["minimum_definition_coverage"])
                else "MEASUREMENT_COVERAGE_LIMITED"
            )
        else:
            for state in STATE_TYPES:
                row[f"support_{state.lower()}"] = np.nan
                row[f"mean_p_{state.lower()}"] = np.nan
            row.update(
                {
                    "modal_state": None,
                    "state_support": np.nan,
                    "state_entropy": np.nan,
                    "state_status": "BLOCKED_EXPOSURE_COVERAGE",
                }
            )
        rows.append(row)
    return raw, pd.DataFrame(rows)


def _metadata_from_peer(peer: pd.DataFrame) -> pd.DataFrame:
    columns = [column for column in ["country_code", "region_name", "income_level"] if column in peer]
    return peer[columns].drop_duplicates("country_code") if columns else pd.DataFrame(columns=["country_code"])


def _all_transition_matrices(state_panel: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    global_matrix = transition_matrix(state_panel)
    global_matrix["stratum_type"] = "global"
    global_matrix["stratum_value"] = "all"
    frames.append(global_matrix)
    merged = state_panel.merge(metadata, on="country_code", how="left")
    for column, label in [("region_name", "region"), ("income_level", "income")]:
        if column not in merged:
            continue
        subset = merged.dropna(subset=[column])
        if subset.empty:
            continue
        matrix = transition_matrix(subset, strata=[column]).rename(columns={column: "stratum_value"})
        matrix["stratum_type"] = label
        frames.append(matrix)
    columns = ["stratum_type", "stratum_value", "from_state", "to_state", "transition_count", "transition_probability"]
    return pd.concat(frames, ignore_index=True)[columns]


def _transition_strata_coverage(state_panel: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    inventory = set(state_panel["country_code"].dropna().astype(str))
    observed = set(
        state_panel.loc[state_panel["state_status"].eq("OBSERVED"), "country_code"].dropna().astype(str)
    )
    metadata_indexed = metadata.drop_duplicates("country_code").set_index("country_code")
    rows = []
    for stratum_type, column in [("global", None), ("region", "region_name"), ("income", "income_level")]:
        if column is None:
            assigned = inventory
            strata = 1
        elif column in metadata_indexed:
            assigned = set(metadata_indexed.index[metadata_indexed[column].notna()].astype(str)) & inventory
            strata = int(metadata_indexed.loc[list(assigned), column].nunique()) if assigned else 0
        else:
            assigned = set()
            strata = 0
        rows.append(
            {
                "stratum_type": stratum_type,
                "countries_total": len(inventory),
                "countries_with_stratum": len(assigned),
                "countries_with_observed_state": len(observed & assigned),
                "strata": strata,
                "stratum_coverage": len(assigned) / len(inventory) if inventory else np.nan,
                "coverage_status": (
                    "COMPLETE" if assigned == inventory else "PARTIAL_METADATA_COVERAGE"
                ),
            }
        )
    return pd.DataFrame(rows)


def _endpoint_paths(state_panel: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    observed = state_panel.loc[state_panel["state_status"].eq("OBSERVED")].copy()

    def mode(values: pd.Series) -> str | None:
        counts = values.value_counts()
        if counts.empty:
            return None
        return max(STATE_TYPES, key=lambda state: (int(counts.get(state, 0)), -STATE_TYPES.index(state)))

    rows = []
    for country_code, group in observed.groupby("country_code"):
        start = mode(group.loc[group["year"].between(2000, 2004), "modal_state"])
        end = mode(group.loc[group["year"].between(2017, 2021), "modal_state"])
        rows.append(
            {
                "country_code": country_code,
                "baseline_state": start,
                "final_state": end,
                "path_status": "OBSERVED" if start and end else "BLOCKED_ENDPOINT_STATE_COVERAGE",
            }
        )
    inventory = state_panel[["country_code"]].drop_duplicates()
    paths = inventory.merge(pd.DataFrame(rows), on="country_code", how="left")
    paths["path_status"] = paths["path_status"].fillna("BLOCKED_ENDPOINT_STATE_COVERAGE")
    return paths.merge(metadata, on="country_code", how="left")


def _context_baselines(panel: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "gdp_per_capita_ppp_constant",
        "urban_population_percent",
        "dpt_immunization",
        "measles_immunization",
        "fertility_rate",
        "health_spending_gdp_percent",
    ]
    exposure = panel.drop_duplicates(["country_code", "year"])
    rows = []
    for country_code, group in exposure.groupby("country_code"):
        row: dict[str, Any] = {"country_code": country_code}
        for column in columns:
            row[f"{column}_baseline"] = pd.to_numeric(
                group.loc[group["year"].between(2000, 2004), column], errors="coerce"
            ).median()
        rows.append(row)
    return pd.DataFrame(rows)


def _complementarity(
    primary: pd.DataFrame, panel: pd.DataFrame, config: dict[str, Any]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    settings = config["analysis"]["complementarity"]
    data = primary.loc[primary["screen_eligible"].fillna(False)].copy()
    data["baseline_log_mortality"] = np.log1p(data["under5_death_rate_per_100k_start"])
    data = data.merge(_context_baselines(panel), on="country_code", how="left")
    nuisance = [
        "baseline_log_mortality",
        "gdp_per_capita_ppp_constant_baseline",
        "urban_population_percent_baseline",
        "dpt_immunization_baseline",
        "measles_immunization_baseline",
        "fertility_rate_baseline",
        "health_spending_gdp_percent_baseline",
    ]
    return complementarity_cross_validation(
        data,
        nuisance_numeric=nuisance,
        folds=int(settings["folds"]),
        ridge_alpha=float(settings["ridge_alpha"]),
        bootstrap_replicates=int(settings["bootstrap_replicates"]),
        minimum_relative_rmse_improvement=float(settings["minimum_relative_rmse_improvement"]),
        minimum_bootstrap_support=float(settings["minimum_bootstrap_support"]),
        seed=int(settings["random_seed"]),
    )


def _jmp_validation(
    panel: pd.DataFrame,
    stable_codes: list[str],
    config: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, list[dict[str, Any]], pd.DataFrame]:
    start_year = int(config["analysis"]["start_year"])
    end_year = int(config["analysis"]["end_year"])
    source = config["official_sources"]["jmp_world_household"]
    world_path = RAW_DIR / "JMP_WASH_HH_2025_world.xlsx"
    registry: list[dict[str, Any]] = []
    status = download_workbook(source["url"], world_path)
    registry.append({"source_id": "JMP_WORLD_HOUSEHOLD", **status, "license": source["license"]})
    normalized_jmp = read_world_household(world_path)
    jmp = normalized_jmp.loc[normalized_jmp["year"].between(start_year, end_year)].copy()
    wdi = panel.drop_duplicates(["country_code", "year"])
    merged = wdi.merge(jmp, on=["country_code", "year"], how="inner")
    settings = config["analysis"]["jmp_validation"]
    comparisons = [
        ("safely_managed_drinking_water", "jmp_water_safely_managed", "safely_managed_water"),
        ("safely_managed_sanitation", "jmp_sanitation_safely_managed", "safely_managed_sanitation"),
    ]
    reconciliation_rows = []
    for wdi_column, jmp_column, measure in comparisons:
        paired = merged[[wdi_column, jmp_column]].dropna()
        difference = paired[wdi_column] - paired[jmp_column]
        mae = float(difference.abs().mean()) if len(paired) else np.nan
        maximum = float(difference.abs().max()) if len(paired) else np.nan
        correlation = float(paired.corr().iloc[0, 1]) if len(paired) > 1 else np.nan
        passed = bool(
            len(paired) >= int(settings["minimum_paired_rows"])
            and pd.notna(mae)
            and mae <= float(settings["reconciliation_tolerance_pp"])
        )
        reconciliation_rows.append(
            {
                "measure": measure,
                "paired_country_years": int(len(paired)),
                "mean_absolute_difference_pp": mae,
                "maximum_absolute_difference_pp": maximum,
                "pearson_correlation": correlation,
                "quality_validation_status": (
                    "PASS_WDI_JMP_RECONCILIATION" if passed else "JMP_WDI_VINTAGE_OR_VALUE_DIVERGENCE"
                ),
                "claim_boundary": "Source reconciliation only; agreement does not validate household use or causal effects.",
            }
        )
    reconciliation = pd.DataFrame(reconciliation_rows)

    coverage_rows = []
    for column in [item for item in jmp if item.startswith("jmp_") and item not in {"jmp_quality_components_observed"}]:
        coverage_rows.append(
            {
                "component": column,
                "country_years_observed": int(jmp[column].notna().sum()),
                "countries_observed": int(jmp.loc[jmp[column].notna(), "country_code"].nunique()),
                "first_year": int(jmp.loc[jmp[column].notna(), "year"].min()) if jmp[column].notna().any() else None,
                "last_year": int(jmp.loc[jmp[column].notna(), "year"].max()) if jmp[column].notna().any() else None,
            }
        )
    coverage = pd.DataFrame(coverage_rows)

    quality_profiles = []
    for country_code, group in jmp.groupby("country_code"):
        final = group.loc[group["year"].between(2017, 2021)]
        row: dict[str, Any] = {"country_code": country_code}
        for column in [item for item in jmp if item.startswith("jmp_")]:
            row[f"{column}_final"] = pd.to_numeric(final[column], errors="coerce").median()
        basic_components = ["jmp_water_at_least_basic", "jmp_sanitation_at_least_basic"]
        quality_components = [
            "jmp_water_on_premises",
            "jmp_water_available_when_needed",
            "jmp_water_free_from_contamination",
            "jmp_sanitation_safely_managed",
            "jmp_basic_hygiene",
        ]
        basic_values = [row[f"{column}_final"] for column in basic_components]
        quality_values = [row[f"{column}_final"] for column in quality_components]
        row["jmp_basic_wash_bottleneck_final"] = min(basic_values) if all(pd.notna(basic_values)) else np.nan
        row["jmp_quality_wash_bottleneck_final"] = min(quality_values) if all(pd.notna(quality_values)) else np.nan
        row["access_quality_gap_pp"] = (
            row["jmp_basic_wash_bottleneck_final"] - row["jmp_quality_wash_bottleneck_final"]
            if pd.notna(row["jmp_basic_wash_bottleneck_final"])
            and pd.notna(row["jmp_quality_wash_bottleneck_final"])
            else np.nan
        )
        quality_profiles.append(row)
    profiles = pd.DataFrame(quality_profiles)

    inequality_frames: list[pd.DataFrame] = []
    template = config["official_sources"]["jmp_inequalities"]["url_template"]
    for country_code in stable_codes:
        url = template.format(country_code=country_code)
        path = RAW_DIR / f"JMP_{country_code}_inequalities.xlsx"
        try:
            source_status = download_workbook(url, path)
            data = read_inequality_summary(path)
            inequality_frames.append(data)
            registry.append(
                {
                    "source_id": f"JMP_INEQUALITY_{country_code}",
                    **source_status,
                    "license": source["license"],
                    "rows_parsed": int(len(data)),
                }
            )
        except (JMPError, ValueError, OSError) as exc:
            registry.append(
                {
                    "source_id": f"JMP_INEQUALITY_{country_code}",
                    "status": "blocked_source_or_parse",
                    "url": url,
                    "path": str(path),
                    "detail": str(exc),
                }
            )
    inequalities = pd.concat(inequality_frames, ignore_index=True) if inequality_frames else pd.DataFrame()
    return reconciliation, coverage, profiles, inequalities, registry, normalized_jmp


def _extension_readiness(config: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for extension_id, specification in config["extension_gates"].items():
        rows.append({"extension_id": extension_id, **specification})
    return pd.DataFrame(rows)


def _evidence_table(
    primary: pd.DataFrame,
    stability: pd.DataFrame,
    temporal: pd.DataFrame,
    peer: pd.DataFrame,
    propensity: pd.DataFrame,
    policies: pd.DataFrame,
    sequence_summary: pd.DataFrame,
    reconciliation: pd.DataFrame,
    inequalities: pd.DataFrame,
    complementarity: pd.DataFrame,
) -> pd.DataFrame:
    evidence = stability.copy()
    evidence = evidence.merge(
        primary[["country_code", "cause_code", "screen_eligible"]],
        on=["country_code", "cause_code"],
        how="left",
        validate="one_to_one",
    )
    evidence = evidence.merge(
        temporal[["country_code", "cause_code", "temporal_replication_status"]],
        on=["country_code", "cause_code"],
        how="left",
        validate="one_to_one",
    )
    evidence = evidence.merge(
        peer[["country_code", "cause_code", "peer_benchmark_status", "peer_residual_z"]],
        on=["country_code", "cause_code"],
        how="left",
        validate="one_to_one",
    )
    evidence = evidence.merge(
        propensity[["country_code", "cause_code", "ipw_status", "inclusion_propensity"]],
        on=["country_code", "cause_code"],
        how="left",
        validate="one_to_one",
    )
    evidence = evidence.merge(
        sequence_summary[
            [
                "country_code",
                "identifiability_status",
                "modal_sequence_type",
                "modal_support",
                "sequence_entropy",
                "definition_coverage",
            ]
        ],
        on="country_code",
        how="left",
        validate="many_to_one",
    )
    policy = policies.rename(columns={"primary_cause_code": "cause_code", "claim_status": "policy_claim_status"})
    policy = policy[["country_code", "cause_code", "policy_claim_status"]].drop_duplicates(
        ["country_code", "cause_code"]
    )
    evidence = evidence.merge(policy, on=["country_code", "cause_code"], how="left", validate="one_to_one")
    evidence["policy_claim_status"] = evidence["policy_claim_status"].fillna("NO_REGISTERED_POLICY_EVENT")
    quality_pass = bool(
        len(reconciliation)
        and reconciliation["quality_validation_status"].eq("PASS_WDI_JMP_RECONCILIATION").all()
    )
    evidence["quality_validation_status"] = (
        "PASS_WDI_JMP_RECONCILIATION" if quality_pass else "JMP_WDI_VINTAGE_OR_VALUE_DIVERGENCE"
    )
    micro_codes = set(inequalities["country_code"].unique()) if len(inequalities) else set()
    evidence["micro_validation_status"] = np.where(
        evidence["country_code"].isin(micro_codes),
        "PASS_WASH_INEQUALITY_VALIDATION",
        np.where(
            evidence["stable_core"].fillna(False),
            "BLOCKED_STABLE_CORE_INEQUALITY_SOURCE",
            "NOT_TARGETED_NON_STABLE_CORE",
        ),
    )
    supported = complementarity.loc[
        complementarity["support_status"].str.startswith("SUPPORT_", na=False), "support_status"
    ].astype(str)
    evidence["complementarity_status"] = (
        ";".join(sorted(set(supported))) if len(supported) else "NO_ALTERNATIVE_MODEL_SUPPORTED"
    )
    evidence["outcome_quality_status"] = "WHO_GHE_MODELLED_OR_OBSERVED_MIX_UNRESOLVED"
    evidence["energy_measurement_status"] = "BLOCKED_NO_COMPARABLE_ANNUAL_ENERGY_USE_RELIABILITY_SERIES"
    domain_audit = evidence.apply(lambda row: pd.Series(evidence_domain_audit(row)), axis=1)
    evidence = pd.concat([evidence, domain_audit], axis=1)
    evidence["evidence_state"] = evidence.apply(evidence_state, axis=1)
    priorities = evidence.apply(lambda row: pd.Series(research_priority(row)), axis=1)
    return pd.concat([evidence, priorities], axis=1)


def _make_figures(
    sequences: pd.DataFrame,
    endpoint_paths: pd.DataFrame,
    complementarity: pd.DataFrame,
    inequalities: pd.DataFrame,
    evidence: pd.DataFrame,
) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []

    fig, ax = plt.subplots(figsize=(9, 5.2))
    counts = sequences["identifiability_status"].value_counts()
    labels = [item.replace("_", " ").title() for item in counts.index]
    bars = ax.barh(labels[::-1], counts.values[::-1], color="#347a78")
    ax.bar_label(bars, padding=3)
    ax.set_xlabel("Countries")
    ax.set_title("Infrastructure transition identifiability across 54 definitions")
    fig.tight_layout()
    path = FIGURE_DIR / "figure1_transition_identifiability.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    paths.append(str(path))

    matrix = endpoint_paths.loc[endpoint_paths["path_status"].eq("OBSERVED")].pivot_table(
        index="baseline_state", columns="final_state", values="country_code", aggfunc="count", fill_value=0
    ).reindex(index=STATE_TYPES, columns=STATE_TYPES, fill_value=0)
    fig, ax = plt.subplots(figsize=(7.3, 6.0))
    image = ax.imshow(matrix.to_numpy(), cmap="YlGnBu")
    for i in range(len(STATE_TYPES)):
        for j in range(len(STATE_TYPES)):
            ax.text(j, i, int(matrix.iloc[i, j]), ha="center", va="center", color="black")
    ax.set_xticks(range(len(STATE_TYPES)), [item.replace("_", "\n") for item in STATE_TYPES])
    ax.set_yticks(range(len(STATE_TYPES)), [item.replace("_", " ") for item in STATE_TYPES])
    ax.set_xlabel("Final state, 2017–2021")
    ax.set_ylabel("Baseline state, 2000–2004")
    ax.set_title("Model-averaged infrastructure state paths")
    fig.colorbar(image, ax=ax, label="Countries")
    fig.tight_layout()
    path = FIGURE_DIR / "figure2_multistate_endpoint_paths.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    paths.append(str(path))

    candidates = complementarity.loc[
        complementarity["model"].isin(["interaction", "bottleneck", "two_dimensional_smooth"])
    ].copy()
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    x = np.arange(len(candidates))
    values = candidates["rmse_improvement_vs_additive"].to_numpy(dtype=float)
    lower = values - candidates["cluster_bootstrap_ci_low"].to_numpy(dtype=float)
    upper = candidates["cluster_bootstrap_ci_high"].to_numpy(dtype=float) - values
    colors = np.where(candidates["support_status"].eq("NO_OUT_OF_COUNTRY_PREDICTIVE_SUPPORT"), "#9aa0a6", "#d65f5f")
    ax.errorbar(x, values, yerr=np.vstack([lower, upper]), fmt="none", ecolor="#333333", capsize=4)
    ax.scatter(x, values, s=75, c=colors)
    ax.axhline(0, color="black", linewidth=1, linestyle="--")
    ax.set_xticks(x, [item.replace("_", "\n") for item in candidates["model"]])
    ax.set_ylabel("OOF RMSE improvement vs additive")
    ax.set_title("Descriptive complementarity and bottleneck model comparison")
    ax.legend(
        handles=[
            Line2D([0], [0], marker="o", color="none", markerfacecolor="#d65f5f", markeredgecolor="none",
                   label="Passes prespecified 2% / 90% gate"),
            Line2D([0], [0], marker="o", color="none", markerfacecolor="#9aa0a6", markeredgecolor="none",
                   label="Does not pass gate"),
        ],
        loc="upper right",
        fontsize=8,
    )
    fig.tight_layout()
    path = FIGURE_DIR / "figure3_complementarity_model_comparison.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    paths.append(str(path))

    fig, ax = plt.subplots(figsize=(9.0, 5.2))
    if len(inequalities):
        latest = inequalities.sort_values("year").groupby(["country_code", "varname"], as_index=False).tail(1)
        variables = [item for item in ["w_bas", "s_bas", "h_bas", "wsh_bas", "s_od"] if item in set(latest["varname"])]
        variable_labels = {
            "w_bas": "Basic water",
            "s_bas": "Basic sanitation",
            "h_bas": "Basic hygiene",
            "wsh_bas": "All three basic services",
            "s_od": "Open defecation",
        }
        for index, variable in enumerate(variables):
            group = latest.loc[latest["varname"].eq(variable)].sort_values("country_code")
            offsets = np.linspace(-0.28, 0.28, max(len(variables), 1))[index]
            countries = sorted(latest["country_code"].unique())
            positions = [countries.index(code) + offsets for code in group["country_code"]]
            ax.scatter(positions, group["disadvantage_gap_pp"], label=variable_labels[variable], s=55)
        ax.set_xticks(range(len(countries)), countries)
        ax.legend(title="JMP measure", ncol=min(5, len(variables)), fontsize=8)
        ax.axhline(0, color="black", linewidth=1)
        ax.set_ylabel("Wealth disadvantage gap (percentage points)")
    else:
        ax.text(0.5, 0.5, "JMP inequality validation blocked", ha="center", va="center", transform=ax.transAxes)
        ax.set_xticks([])
        ax.set_yticks([])
    ax.set_title("Stable-core WASH inequality evidence from household surveys")
    fig.tight_layout()
    path = FIGURE_DIR / "figure4_stable_core_wash_inequality.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    paths.append(str(path))

    fig, ax = plt.subplots(figsize=(8.0, 5.3))
    stable = evidence["stable_core"].fillna(False)
    ax.scatter(
        evidence.loc[~stable, "sequence_entropy"],
        evidence.loc[~stable, "voi_score"],
        alpha=0.45,
        s=25,
        color="#7f8c8d",
        label="Other country–cause rows",
    )
    ax.scatter(
        evidence.loc[stable, "sequence_entropy"],
        evidence.loc[stable, "voi_score"],
        alpha=0.9,
        s=70,
        color="#c0392b",
        label="Stable mismatch core",
    )
    ax.set_xlabel("Sequence uncertainty (normalized entropy)")
    ax.set_ylabel("Value-of-information score")
    ax.set_ylim(-2, 102)
    ax.set_title("Research-priority screen—not country performance")
    ax.legend()
    fig.tight_layout()
    path = FIGURE_DIR / "figure5_value_of_information.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    paths.append(str(path))
    return paths


def _write_reports(
    manifest: dict[str, Any],
    sequences: pd.DataFrame,
    endpoint_paths: pd.DataFrame,
    complementarity: pd.DataFrame,
    reconciliation: pd.DataFrame,
    inequalities: pd.DataFrame,
    evidence: pd.DataFrame,
    readiness: pd.DataFrame,
) -> None:
    ident_counts = sequences["identifiability_status"].value_counts().to_dict()
    path_counts = endpoint_paths.loc[endpoint_paths["path_status"].eq("OBSERVED")].groupby(
        ["baseline_state", "final_state"]
    ).size().sort_values(ascending=False).head(6).to_dict()
    model_rows = complementarity.set_index("model")
    supported_models = complementarity.loc[
        complementarity["support_status"].str.startswith("SUPPORT_", na=False), ["model", "support_status"]
    ].to_dict("records")
    quality_counts = reconciliation["quality_validation_status"].value_counts().to_dict()
    evidence_counts = evidence["evidence_state"].value_counts().to_dict()
    blocked_extensions = readiness["status"].str.startswith("BLOCKED_").sum()
    report = f"""# Infectious-mortality innovation-layer report

**Run status:** `{manifest['status']}`
**Requested analysis period:** `{manifest['requested_period']}`
**Claim boundary:** {manifest['claim_boundary']}

## Results now completed

- Transition identifiability was evaluated across {manifest['sequence_definitions_per_country']} prespecified definitions for {manifest['countries']} countries. States were `{json.dumps(ident_counts, ensure_ascii=False, sort_keys=True)}`. Model-support proportions are empirical sensitivity frequencies, not posterior or causal pathway probabilities.
- Fuzzy multistate analysis covered {manifest['multistate_country_years']} country-years across {manifest['multistate_definitions']} definitions. The most frequent observed baseline-to-final paths were `{json.dumps({str(key): value for key, value in path_counts.items()}, ensure_ascii=False)}`.
- Region and income transition strata each covered {manifest['transition_strata_coverage']['region']['countries_with_stratum']} of {manifest['countries']} countries because those labels originate in the eligible peer-benchmark table; global paths retained all countries and {manifest['endpoint_path_status_counts'].get('BLOCKED_ENDPOINT_STATE_COVERAGE', 0)} countries had blocked endpoint states.
- Country-grouped complementarity models used {int(model_rows.loc['additive', 'countries'])} countries. The additive OOF RMSE was {model_rows.loc['additive', 'oof_rmse']:.6f}; supported alternatives were `{json.dumps(supported_models, ensure_ascii=False)}`. Support means improved prediction under the prespecified gate, not causal synergy.
- WDI/JMP reconciliation states were `{json.dumps(quality_counts, ensure_ascii=False, sort_keys=True)}`. Stable-core inequality validation produced {len(inequalities)} survey-measure rows; linked child infection outcomes were not contained in these workbooks and remain blocked.
- Evidence states were `{json.dumps(evidence_counts, ensure_ascii=False, sort_keys=True)}`. Measurement, temporal, peer, selection, sequence, service-quality, micro-validation, and policy inputs remain visible in `evidence_domain_summary`; `evidence_limiting_domains` prevents a merged label from hiding a failed or unavailable domain. Value-of-information is a transparent next-study priority, not a ranking of countries, governments, or intervention need.

## Improvements deliberately kept out of the current result claims

All {int(blocked_extensions)} climate, energy-use/reliability, infection-linked microdata, target-trial, and randomized-trial extensions retain explicit `BLOCKED_*` states. Each has a prespecified estimand, required inputs, falsification tests, and stop rule in `extension_readiness.csv`. This resolves the earlier ambiguity between an innovative idea and completed evidence without pretending that unavailable data or an unconducted trial exist.

## Remaining limitations

WHO GHE mortality is ecological and may be model-derived; model-support frequencies depend on the prespecified definition grid; fuzzy states operationalize rather than discover service thresholds; out-of-country prediction does not eliminate confounding; JMP national estimates cannot validate fuel stacking, electricity reliability, or individual child outcomes; and inequality workbooks quantify within-country WASH gradients without linking them to infection events.
"""
    (REPORT_DIR / "INNOVATION_RUN_REPORT.md").write_text(report, encoding="utf-8")

    manuscript = f"""# Beyond access: identifiability, multistate paths, and complementarity of WASH–household-energy transitions in global child infectious mortality, 2000–2021

## Structured abstract

**Background:** National WASH and household-energy coverage can change gradually, cross thresholds at different times, or remain too sparsely measured for a transition order to be identified. Treating all absent take-offs as one state obscures these distinctions.

**Methods:** We linked WHO GHE under-five diarrhoeal and lower-respiratory-infection mortality to WDI WASH and household-energy indicators. Above the frozen 36-specification stability screen, we estimated empirical sequence support across 54 prespecified transition definitions; constructed a fuzzy four-state country-year panel across {manifest['multistate_definitions']} measurement definitions; compared additive, interaction, bottleneck, and two-dimensional smooth formulations with country-grouped out-of-fold prediction and country-cluster bootstrap; reconciled WDI with the official WHO/UNICEF JMP 2025 household workbook; and quantified wealth gradients in stable-core countries using JMP survey inequality files. All estimands were descriptive.

**Results:** Identifiability states were `{json.dumps(ident_counts, ensure_ascii=False, sort_keys=True)}`. The state-path analysis included {manifest['multistate_country_years']} country-years. The additive OOF RMSE was {model_rows.loc['additive', 'oof_rmse']:.6f}; alternative-model support states are reported in `complementarity_model_comparison.csv`. JMP reconciliation states were `{json.dumps(quality_counts, ensure_ascii=False, sort_keys=True)}`. The integrated evidence taxonomy yielded `{json.dumps(evidence_counts, ensure_ascii=False, sort_keys=True)}`.

**Conclusions:** The principal contribution is an auditable distinction between identifiable order, gradual non-discrete change, partial transition, ceiling, true non-transition, measurement sensitivity, and coverage failure. Multistate and service-quality evidence sharpen the screening interpretation, while prespecified negative gates prevent predictive complementarity, national access, or survey inequality from being misreported as causal mechanism or clinical evidence.

## Methods and reporting boundary

The locked protocol is `docs/research/2026-07-21-infectious-innovation-protocol.md`. Empirical sequence supports are sensitivity frequencies. Multistate probabilities are fuzzy memberships under stated thresholds and scales. Complementarity support requires both at least 2% out-of-fold RMSE improvement over the additive model and at least 0.90 clustered-bootstrap probability of improvement. The value-of-information score prioritizes additional research and must not be described as country performance, preventable deaths, or intervention effectiveness.

## Discussion

This layer improves innovation by changing the scientific object from a single access–mortality coefficient to the identifiability and path structure of two interacting infrastructure systems. It also makes a negative result informative: failure to assign a discrete order can mean gradual transition, partial transition, ceiling, sparse measurement, or definition sensitivity. Official JMP validation shows what national safely-managed measures contain and what they omit. The study still cannot establish household mechanism, causal policy effects, or clinical efficacy.

## Separate causal and clinical studies

Climate resilience, energy reliability and fuel stacking, infection-linked microvalidation, an India district target-trial emulation, and a randomized-sequence cluster trial are not analyses in this paper. Their exact data and design gates appear in `extension_readiness.csv`. They can become separate papers only after their blockers are resolved.

## Declarations requiring author confirmation

- Funding: TODO_AUTHOR
- Conflicts of interest: TODO_AUTHOR
- Author contributions: TODO_AUTHOR
- Ethics: aggregate secondary analysis; separate microdata or trials require their own approvals.
- Data redistribution: WHO GHE row-level redistribution remains blocked pending dataset-specific licensing clarification; JMP source hashes and retrieval URLs are recorded separately.
"""
    (REPORT_DIR / "INNOVATION_MANUSCRIPT_DRAFT.md").write_text(manuscript, encoding="utf-8")


def run_infectious_innovation(
    config_path: str | Path = "config/infectious_innovation.yml",
) -> dict[str, Any]:
    required_inputs = [
        ADVANCED_PANEL_PATH,
        ADVANCED_MANIFEST_PATH,
        SPECIFICATION_PATH,
        STABILITY_PATH,
        TEMPORAL_PATH,
        PEER_PATH,
        PROPENSITY_PATH,
        POLICY_PATH,
    ]
    missing = [str(path) for path in required_inputs if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Run the advanced infectious analysis first; missing: {missing}")
    started = datetime.now(timezone.utc).isoformat()
    config = load_yaml(config_path)
    start_year = int(config["analysis"]["start_year"])
    end_year = int(config["analysis"]["end_year"])

    def write(path: Path, frame: pd.DataFrame) -> None:
        _write_frame(path, frame, start_year, end_year)

    advanced_manifest = json.loads(ADVANCED_MANIFEST_PATH.read_text(encoding="utf-8"))
    advanced_ready = (
        advanced_manifest.get("status") == "PASS_ADVANCED_COMPUTATION"
        and all(advanced_manifest.get("completion_gates", {}).values())
        and advanced_manifest.get("requested_period") == f"{start_year}-{end_year}"
    )
    panel = pd.read_csv(ADVANCED_PANEL_PATH)
    specifications = pd.read_csv(SPECIFICATION_PATH)
    primary = specifications.loc[specifications["is_primary_spec"].fillna(False)].copy()
    stability = pd.read_csv(STABILITY_PATH)
    temporal = pd.read_csv(TEMPORAL_PATH)
    peer = pd.read_csv(PEER_PATH)
    propensity = pd.read_csv(PROPENSITY_PATH)
    policies = pd.read_csv(POLICY_PATH)

    sequence_definitions, sequence_summary = _sequence_definitions(panel, config)
    write(REPORT_DIR / "sequence_definition_grid.csv", sequence_definitions)
    write(REPORT_DIR / "transition_identifiability.csv", sequence_summary)

    state_definitions, state_panel = _multistate(panel, config)
    write(REPORT_DIR / "multistate_definition_grid.csv", state_definitions)
    write(REPORT_DIR / "multistate_country_year.csv", state_panel)
    metadata = _metadata_from_peer(peer)
    transition_matrices = _all_transition_matrices(state_panel, metadata)
    strata_coverage = _transition_strata_coverage(state_panel, metadata)
    endpoint_paths = _endpoint_paths(state_panel, metadata)
    write(REPORT_DIR / "multistate_transition_matrices.csv", transition_matrices)
    write(REPORT_DIR / "multistate_transition_strata_coverage.csv", strata_coverage)
    write(REPORT_DIR / "multistate_endpoint_paths.csv", endpoint_paths)

    complementarity, predictions = _complementarity(primary, panel, config)
    write(REPORT_DIR / "complementarity_model_comparison.csv", complementarity)
    write(REPORT_DIR / "complementarity_oof_predictions.csv", predictions)

    stable_codes = sorted(stability.loc[stability["stable_core"].fillna(False), "country_code"].unique())
    (
        reconciliation,
        quality_coverage,
        quality_profiles,
        inequalities,
        source_registry,
        normalized_jmp,
    ) = _jmp_validation(panel, stable_codes, config)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(PROCESSED_DIR / "jmp_service_quality_country_year.csv", normalized_jmp)
    write(REPORT_DIR / "jmp_wdi_reconciliation.csv", reconciliation)
    write(REPORT_DIR / "jmp_quality_coverage.csv", quality_coverage)
    write(REPORT_DIR / "jmp_quality_country_profiles.csv", quality_profiles)
    write(REPORT_DIR / "stable_core_jmp_inequalities.csv", inequalities)
    write(REPORT_DIR / "jmp_source_registry.csv", pd.DataFrame(source_registry))

    readiness = _extension_readiness(config)
    write(REPORT_DIR / "extension_readiness.csv", readiness)
    evidence = _evidence_table(
        primary,
        stability,
        temporal,
        peer,
        propensity,
        policies,
        sequence_summary,
        reconciliation,
        inequalities,
        complementarity,
    )
    write(REPORT_DIR / "integrated_evidence_states.csv", evidence)
    priority = evidence[
        [
            "country_code",
            "country_name",
            "cause_code",
            "cause_name",
            "voi_score",
            "voi_tier",
            "ranking_boundary",
            "evidence_state",
        ]
    ].sort_values(["voi_score", "country_code", "cause_code"], ascending=[False, True, True])
    write(REPORT_DIR / "research_priority_voi.csv", priority)
    figures = _make_figures(sequence_summary, endpoint_paths, complementarity, inequalities, evidence)

    expected_sequence_definitions = int(sequence_definitions.groupby("country_code").size().iloc[0])
    expected_state_definitions = int(state_definitions.groupby(["country_code", "year"]).size().iloc[0])
    sequence_support_columns = [f"support_{sequence.lower()}" for sequence in SEQUENCE_TYPES]
    observed_sequence = sequence_summary["sequence_definitions"].gt(0)
    sequence_sums_ok = bool(
        np.allclose(sequence_summary.loc[observed_sequence, sequence_support_columns].sum(axis=1), 1.0)
    )
    state_support_columns = [f"support_{state.lower()}" for state in STATE_TYPES]
    observed_states = state_panel["state_definitions_observed"].gt(0)
    state_sums_ok = bool(np.allclose(state_panel.loc[observed_states, state_support_columns].sum(axis=1), 1.0))
    source_complete = bool(source_registry) and all(
        item.get("status") in {"success", "cached_success"} for item in source_registry
    )
    completion_gates = {
        "advanced_layer_ready": bool(advanced_ready),
        "country_coverage_complete": sequence_summary["country_code"].nunique() == panel["country_code"].nunique(),
        "sequence_grid_complete": expected_sequence_definitions == 54 and sequence_sums_ok,
        "multistate_grid_complete": expected_state_definitions == 36 and state_sums_ok,
        "transition_probabilities_complete": bool(
            np.allclose(
                transition_matrices.groupby(["stratum_type", "stratum_value", "from_state"])[
                    "transition_probability"
                ].sum(),
                1.0,
            )
        ),
        "transition_strata_coverage_reported": set(strata_coverage["stratum_type"]) == {
            "global",
            "region",
            "income",
        },
        "endpoint_country_coverage_complete": endpoint_paths["country_code"].nunique()
        == panel["country_code"].nunique(),
        "complementarity_models_complete": set(complementarity["model"]) == {
            "baseline_context",
            "additive",
            "interaction",
            "bottleneck",
            "two_dimensional_smooth",
        },
        "jmp_sources_complete": source_complete,
        "jmp_normalized_source_preserved": bool(
            len(normalized_jmp)
            and normalized_jmp["year"].min() <= start_year
            and normalized_jmp["year"].max() >= end_year
            and normalized_jmp["year"].gt(end_year).any()
        ),
        "jmp_reconciliation_complete": len(reconciliation) == 2,
        "stable_core_inequality_files_complete": len(stable_codes) == len(
            [item for item in source_registry if item["source_id"].startswith("JMP_INEQUALITY_")]
        ),
        "evidence_rows_complete": len(evidence) == len(stability),
        "extension_states_explicit": len(readiness) == 5 and readiness["status"].str.startswith("BLOCKED_").all(),
        "figures_complete": len(figures) == 5 and all(Path(path).exists() for path in figures),
    }
    completion_gates = {key: bool(value) for key, value in completion_gates.items()}
    status = "PASS_INNOVATION_COMPUTATION" if all(completion_gates.values()) else "DEGRADED_INNOVATION_COMPUTATION"
    manifest = {
        "status": status,
        "started_at_utc": started,
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "requested_period": f"{start_year}-{end_year}",
        "config_path": str(config_path),
        "config_sha256": _sha256(Path(config_path)),
        "advanced_panel_path": str(ADVANCED_PANEL_PATH),
        "advanced_panel_sha256": _sha256(ADVANCED_PANEL_PATH),
        "advanced_panel_rows": int(len(panel)),
        "advanced_manifest_path": str(ADVANCED_MANIFEST_PATH),
        "advanced_manifest_sha256": _sha256(ADVANCED_MANIFEST_PATH),
        "countries": int(panel["country_code"].nunique()),
        "sequence_definitions_per_country": expected_sequence_definitions,
        "identifiability_status_counts": sequence_summary["identifiability_status"].value_counts().to_dict(),
        "multistate_definitions": expected_state_definitions,
        "multistate_country_years": int(len(state_panel)),
        "transition_strata_coverage": strata_coverage.set_index("stratum_type").to_dict("index"),
        "endpoint_path_status_counts": endpoint_paths["path_status"].value_counts().to_dict(),
        "complementarity_support_counts": complementarity["support_status"].value_counts().to_dict(),
        "jmp_quality_status_counts": reconciliation["quality_validation_status"].value_counts().to_dict(),
        "jmp_normalized_rows": int(len(normalized_jmp)),
        "jmp_normalized_year_range": [
            int(normalized_jmp["year"].min()),
            int(normalized_jmp["year"].max()),
        ],
        "stable_core_countries": stable_codes,
        "inequality_rows": int(len(inequalities)),
        "evidence_state_counts": evidence["evidence_state"].value_counts().to_dict(),
        "completion_gates": completion_gates,
        "source_registry": source_registry,
        "figures": figures,
        "claim_boundary": config["study"]["claim_boundary"],
        "public_redistribution_status": "BLOCKER_GHE_REDISTRIBUTION_LICENSE",
    }
    write_json(REPORT_DIR / "innovation_manifest.json", manifest)
    _write_reports(
        manifest,
        sequence_summary,
        endpoint_paths,
        complementarity,
        reconciliation,
        inequalities,
        evidence,
        readiness,
    )
    return manifest
