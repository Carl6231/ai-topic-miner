#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from topic_miner.causal_policy import (
    EVENT_TIMES,
    bootstrap_event_study,
    build_pre_treatment_covariates,
    joint_pretrend_test,
    match_nearest_controls,
    standardized_balance,
    unit_event_effects,
)


ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "reports" / "manuscript_package_v13_method_revision" / "analysis"
PANEL_PATH = ANALYSIS / "annual_panel_analysis.csv"
TRAJECTORY_PATH = ANALYSIS / "trajectory_audit.csv"
POLICY_PATH = (
    ROOT
    / "data"
    / "raw"
    / "worldbank_carbon_pricing"
    / "verified_country_policy_adoption_2026.csv"
)
SOURCE_MANIFEST = POLICY_PATH.with_name("source_manifest.json")
BOOTSTRAP_REPLICATES = 1999
RANDOM_SEED = 20260718
PRE_YEARS = 5
POST_YEARS = 5
MATCHES_PER_TREATED = 5


EEA_CODES = {
    "AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN",
    "FRA", "DEU", "GRC", "HUN", "ISL", "IRL", "ITA", "LVA", "LTU",
    "LUX", "MLT", "NLD", "NOR", "POL", "PRT", "ROU", "SVK", "SVN",
    "ESP", "SWE", "GBR",
}
NONABSORBING_OR_SUBNATIONAL_PREEXPOSURE = {"AUS", "CAN", "CHN", "KAZ", "USA"}
PRIMARY_EXCLUSIONS = EEA_CODES | NONABSORBING_OR_SUBNATIONAL_PREEXPOSURE


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv(frame: pd.DataFrame, name: str) -> Path:
    path = ANALYSIS / name
    frame.to_csv(path, index=False)
    return path


def main() -> None:
    panel = pd.read_csv(PANEL_PATH)
    trajectory = pd.read_csv(TRAJECTORY_PATH)
    policy = pd.read_csv(POLICY_PATH)
    primary_codes = set(trajectory["country_code"].astype(str))
    regions = trajectory.set_index("country_code")["region"]
    adoption = policy.set_index("country_code")["first_national_direct_pricing_year"]

    continuous = policy["policy_history"].eq("continuous")
    eligible = policy.loc[
        continuous
        & policy["country_code"].isin(primary_codes - PRIMARY_EXCLUSIONS)
        & policy["first_national_direct_pricing_year"].between(
            1990 + PRE_YEARS, 2023 - POST_YEARS
        )
    ].copy()
    eligible = eligible.sort_values(["first_national_direct_pricing_year", "country_code"])

    matches = []
    match_rows: list[dict[str, object]] = []
    balance_rows: list[dict[str, float | str]] = []
    covariate_names = [
        "outcome_level",
        "outcome_slope",
        "log_energy_pc",
        "log_gdp_pc",
        "fertility",
        "log_under5",
    ]
    for cohort, cohort_frame in eligible.groupby("first_national_direct_pricing_year"):
        cohort = int(cohort)
        treated_codes = cohort_frame["country_code"].astype(str).tolist()
        control_codes = []
        for code in sorted(primary_codes - PRIMARY_EXCLUSIONS - set(treated_codes)):
            first_adoption = adoption.get(code, np.nan)
            if pd.isna(first_adoption) or float(first_adoption) > cohort + POST_YEARS:
                control_codes.append(code)
        covariates = build_pre_treatment_covariates(panel, cohort, "log_co2_pc")
        cohort_matches = match_nearest_controls(
            covariates,
            treated_codes,
            control_codes,
            regions,
            matches_per_treated=MATCHES_PER_TREATED,
        )
        for match in cohort_matches:
            match = replace(match, cohort=cohort)
            matches.append(match)
            for rank, (control, distance) in enumerate(
                zip(match.control_codes, match.distances, strict=True), start=1
            ):
                match_rows.append(
                    {
                        "treated_code": match.treated_code,
                        "cohort": cohort,
                        "control_code": control,
                        "match_rank": rank,
                        "standardized_distance": distance,
                        "treated_region": regions.get(match.treated_code),
                        "control_region": regions.get(control),
                    }
                )
            for covariate in covariate_names:
                balance_rows.append(
                    {
                        "treated_code": match.treated_code,
                        "cohort": str(cohort),
                        "covariate": covariate,
                        "group": "treated",
                        "value": float(covariates.loc[match.treated_code, covariate]),
                    }
                )
                for control in match.control_codes:
                    balance_rows.append(
                        {
                            "treated_code": match.treated_code,
                            "cohort": str(cohort),
                            "covariate": covariate,
                            "group": "matched_control",
                            "value": float(covariates.loc[control, covariate]),
                        }
                    )

    matched_treated = {match.treated_code for match in matches}
    treated_units = eligible.assign(
        matched=eligible["country_code"].isin(matched_treated),
        primary_design_exclusion="",
    )
    all_policy = policy.copy()
    all_policy["primary_design_exclusion"] = np.select(
        [
            all_policy["country_code"].isin(EEA_CODES),
            all_policy["country_code"].isin(NONABSORBING_OR_SUBNATIONAL_PREEXPOSURE),
            ~all_policy["policy_history"].eq("continuous"),
            ~all_policy["first_national_direct_pricing_year"].between(1995, 2018),
        ],
        [
            "regional_EU_ETS_or_EEA_exposure",
            "nonabsorbing_or_subnational_preexposure",
            "noncontinuous_policy_history",
            "insufficient_five_year_pre_or_post_window",
        ],
        default="",
    )
    all_policy["included_primary_design"] = all_policy["country_code"].isin(
        matched_treated
    )

    unit_frames = []
    event_frames = []
    bootstrap_by_outcome: dict[str, np.ndarray] = {}
    pretrend_tests: dict[str, dict[str, float | int]] = {}
    post_summary_rows = []
    outcomes = {
        "log_co2_pc": "primary",
        "log_energy_pc": "secondary",
        "log_under5": "exploratory_negative_control",
    }
    for outcome, role in outcomes.items():
        units = pd.concat(
            [unit_event_effects(panel, outcome, match) for match in matches],
            ignore_index=True,
        )
        units["outcome"] = outcome
        units["outcome_role"] = role
        unit_frames.append(units)
        event_study, bootstrap = bootstrap_event_study(
            units,
            replicates=BOOTSTRAP_REPLICATES,
            random_state=RANDOM_SEED + list(outcomes).index(outcome),
        )
        event_study["outcome"] = outcome
        event_study["outcome_role"] = role
        event_frames.append(event_study)
        bootstrap_by_outcome[outcome] = bootstrap
        pretrend_tests[outcome] = joint_pretrend_test(event_study, bootstrap)
        post = event_study.loc[event_study["event_time"].between(0, POST_YEARS)]
        post_distribution = bootstrap[:, [EVENT_TIMES.index(value) for value in range(0, 6)]].mean(axis=1)
        estimate = float(post["estimate"].mean())
        lower_tail = ((post_distribution <= 0).sum() + 1) / (len(post_distribution) + 1)
        upper_tail = ((post_distribution >= 0).sum() + 1) / (len(post_distribution) + 1)
        post_summary_rows.append(
            {
                "outcome": outcome,
                "outcome_role": role,
                "average_event_0_to_5_log_effect": estimate,
                "ci_low": float(np.quantile(post_distribution, 0.025)),
                "ci_high": float(np.quantile(post_distribution, 0.975)),
                "two_sided_p_value": float(min(1.0, 2 * min(lower_tail, upper_tail))),
                "approximate_percent_change": float(np.expm1(estimate) * 100),
                "n_treated_countries": len(matches),
            }
        )

    unit_effects = pd.concat(unit_frames, ignore_index=True)
    event_study = pd.concat(event_frames, ignore_index=True)
    cohort_effects = (
        unit_effects.groupby(["outcome", "outcome_role", "cohort", "event_time"])["effect"]
        .agg(["mean", "count"])
        .reset_index()
        .rename(columns={"mean": "estimate", "count": "n_treated_countries"})
    )
    balance = standardized_balance(balance_rows)
    max_smd = float(balance["absolute_standardized_mean_difference"].max())
    primary_pretrend = pretrend_tests["log_co2_pc"]
    gate_checks = {
        "at_least_eight_treated_countries": len(matches) >= 8,
        "all_eligible_treated_units_matched": len(matches) == len(eligible),
        "five_controls_per_treated_country": all(
            len(match.control_codes) == MATCHES_PER_TREATED for match in matches
        ),
        "maximum_absolute_smd_at_most_0_25": max_smd <= 0.25,
        "joint_primary_outcome_pretrend_p_at_least_0_05": float(
            primary_pretrend["p_value"]
        )
        >= 0.05,
        "absorbing_treatment_and_no_regional_preexposure": all(
            code not in PRIMARY_EXCLUSIONS for code in matched_treated
        ),
    }
    failed_checks = [name for name, passed in gate_checks.items() if not passed]
    status = "CONDITIONALLY_IDENTIFIED" if not failed_checks else "NOT_IDENTIFIED"
    gate = {
        "status": status,
        "estimand": (
            "Matched group-time average treatment effect of first national direct carbon "
            "pricing adoption, averaged equally across treated countries and event years."
        ),
        "primary_outcome": "log CO2e per capita excluding LULUCF",
        "reference_event_time": -1,
        "event_window": [-5, 5],
        "n_eligible_treated_countries": int(len(eligible)),
        "n_matched_treated_countries": int(len(matches)),
        "treated_countries": sorted(matched_treated),
        "cohorts": sorted(int(value) for value in eligible["first_national_direct_pricing_year"].unique()),
        "max_absolute_standardized_mean_difference": max_smd,
        "primary_pretrend_joint_test": primary_pretrend,
        "checks": gate_checks,
        "failed_checks": failed_checks,
        "interpretation": (
            "A conditional causal interpretation requires every gate to pass plus the usual "
            "unverifiable no-unmeasured-confounding and no-interference assumptions."
            if status == "CONDITIONALLY_IDENTIFIED"
            else "The policy estimates are design diagnostics only and must not be described as causal effects."
        ),
        "exclusions": {
            "regional_exposure": sorted(EEA_CODES),
            "nonabsorbing_or_subnational_preexposure": sorted(
                NONABSORBING_OR_SUBNATIONAL_PREEXPOSURE
            ),
        },
    }

    output_paths = [
        write_csv(all_policy, "causal_policy_country_eligibility.csv"),
        write_csv(treated_units, "causal_policy_treated_units.csv"),
        write_csv(pd.DataFrame(match_rows), "causal_policy_matches.csv"),
        write_csv(balance, "causal_policy_balance.csv"),
        write_csv(unit_effects, "causal_policy_unit_effects.csv"),
        write_csv(event_study, "causal_policy_event_study.csv"),
        write_csv(cohort_effects, "causal_policy_cohort_effects.csv"),
        write_csv(pd.DataFrame(post_summary_rows), "causal_policy_post_summary.csv"),
    ]
    gate_path = ANALYSIS / "causal_policy_identification_gate.json"
    gate_path.write_text(json.dumps(gate, indent=2) + "\n", encoding="utf-8")
    output_paths.append(gate_path)
    protocol_path = ANALYSIS / "causal_policy_design_protocol.md"
    protocol_path.write_text(
        "# Carbon-pricing policy design protocol\n\n"
        "- Exposure: first World Bank-listed national direct carbon tax or ETS implementation year.\n"
        "- Unit: country-year; outcome years: 1990-2023.\n"
        "- Primary outcome: log CO2e per capita excluding LULUCF.\n"
        "- Secondary outcome: log energy use per capita. Under-five mortality is exploratory and is not a direct policy endpoint.\n"
        "- Eligible adoption: 1995-2018, giving five observed years before and after adoption.\n"
        "- Design: cohort-specific, five-nearest-control matched group-time DID using not-yet-treated or never-treated controls.\n"
        "- Matching variables: pre-policy outcome level and slope, energy, GDP PPP per capita, fertility and under-five mortality.\n"
        "- Primary exclusion: EU/EEA regional ETS exposure, policy reversal/suspension, and known subnational pre-exposure that violates an absorbing national-treatment definition.\n"
        "- Event-study reference: year -1; reported window: -5 through +5.\n"
        "- Uncertainty: 1,999 treated-country cluster bootstrap resamples.\n"
        "- Identification gate: at least eight treated countries, complete matching, five controls per treated country, maximum absolute SMD <=0.25, and joint pretrend p>=0.05.\n"
        "- Claim rule: failure of any gate yields NOT_IDENTIFIED; estimates then remain diagnostics only.\n",
        encoding="utf-8",
    )
    output_paths.append(protocol_path)
    manifest = {
        "script": str(Path(__file__).relative_to(ROOT)),
        "random_seed": RANDOM_SEED,
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "policy_source": json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8")),
        "input_sha256": {
            str(PANEL_PATH.relative_to(ROOT)): sha256(PANEL_PATH),
            str(TRAJECTORY_PATH.relative_to(ROOT)): sha256(TRAJECTORY_PATH),
            str(POLICY_PATH.relative_to(ROOT)): sha256(POLICY_PATH),
        },
        "identification_gate": gate,
        "outputs": [
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in output_paths
        ],
    }
    manifest_path = ANALYSIS / "causal_policy_analysis_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(gate, indent=2))


if __name__ == "__main__":
    main()
