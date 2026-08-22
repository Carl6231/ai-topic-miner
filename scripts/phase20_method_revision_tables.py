#!/usr/bin/env python3
"""Build editable table-source CSVs for the method-revision manuscript."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports" / "manuscript_package_v13_method_revision"
ANALYSIS = PACKAGE / "analysis"
TABLES = PACKAGE / "tables"

STATE_ORDER = [
    "CO2 decline | energy decline",
    "CO2 decline | energy stable",
    "CO2 decline | energy rise",
    "CO2 stable | energy decline",
    "CO2 stable | energy stable",
    "CO2 stable | energy rise",
    "CO2 rise | energy decline",
    "CO2 rise | energy stable",
    "CO2 rise | energy rise",
]


def median_iqr(values: pd.Series, *, percent: bool = False, digits: int = 1) -> str:
    clean = values.dropna().astype(float)
    if percent:
        clean = clean * 100
    median = clean.median()
    low = clean.quantile(0.25)
    high = clean.quantile(0.75)
    return f"{median:.{digits}f} [{low:.{digits}f}, {high:.{digits}f}]"


def table_1() -> pd.DataFrame:
    audit = pd.read_csv(ANALYSIS / "trajectory_audit.csv")
    bootstrap = pd.read_csv(ANALYSIS / "bootstrap_membership.csv")
    merged = audit.merge(
        bootstrap[
            [
                "country_code",
                "bootstrap_top_probability",
                "bootstrap_normalized_entropy",
            ]
        ],
        on="country_code",
        validate="one_to_one",
    )
    rows = []
    for state in STATE_ORDER:
        frame = merged[merged["main_joint_state"].eq(state)]
        rows.append(
            {
                "Joint state": state.replace("CO2 ", "").replace("energy ", ""),
                "n": len(frame),
                "CO2e fitted change, %": median_iqr(frame["co2_fitted_fraction_change"], percent=True),
                "Energy fitted change, %": median_iqr(frame["energy_fitted_fraction_change"], percent=True),
                "Top bootstrap probability": median_iqr(frame["bootstrap_top_probability"], digits=2),
                "Normalized entropy": median_iqr(frame["bootstrap_normalized_entropy"], digits=2),
                "Top probability <0.70, n": int((frame["bootstrap_top_probability"] < 0.70).sum()),
            }
        )
    return pd.DataFrame(rows)


def table_2() -> pd.DataFrame:
    benchmark = pd.read_csv(ANALYSIS / "benchmark_agreement.csv")
    time = pd.read_csv(ANALYSIS / "time_validation_summary.csv")
    rows: list[dict[str, object]] = []
    label = {
        "endpoint": "Single-year endpoint",
        "five_year_mean": "Five-year endpoint means",
        "theil_sen": "Theil-Sen annual trend",
    }
    for record in benchmark.itertuples():
        rows.append(
            {
                "Validation family": "Method benchmark",
                "Definition": label[record.comparison_method],
                "Window": "1990-2023",
                "n": int(record.n_countries),
                "Agreement with primary, %": round(record.agreement_percent, 1),
                "Cohen kappa": round(record.cohen_kappa, 3),
            }
        )
    for record in time.itertuples():
        definition = str(record.window).replace("_", " ")
        rows.append(
            {
                "Validation family": "Time-window validation",
                "Definition": definition,
                "Window": f"{int(record.start_year)}-{int(record.end_year)}",
                "n": int(record.n_countries),
                "Agreement with primary, %": round(record.agreement_with_full_percent, 1),
                "Cohen kappa": "",
            }
        )
    return pd.DataFrame(rows)


def table_3() -> pd.DataFrame:
    data = pd.read_csv(ANALYSIS / "simulation_recovery_summary.csv")
    rows = []
    scenario_order = [
        "low_noise_complete",
        "low_noise_10pct_missing",
        "medium_noise_complete",
        "medium_noise_10pct_missing",
        "high_noise_complete",
        "high_noise_20pct_missing",
    ]
    for scenario in scenario_order:
        frame = data[data["scenario"].eq(scenario)].set_index("method")
        segmented = frame.loc["segmented"]
        rows.append(
            {
                "Scenario": scenario.replace("_", " "),
                "Endpoint accuracy": round(frame.loc["endpoint", "accuracy"], 3),
                "Five-year accuracy": round(frame.loc["five_year_mean", "accuracy"], 3),
                "Segmented accuracy": round(segmented["accuracy"], 3),
                "Theil-Sen accuracy": round(frame.loc["theil_sen", "accuracy"], 3),
                "Breakpoint sensitivity": round(segmented["breakpoint_sensitivity"], 3),
                "Breakpoint PPV": round(segmented["breakpoint_positive_predictive_value"], 3),
                "Median timing error, y": round(segmented["median_absolute_breakpoint_year_error"], 1),
            }
        )
    return pd.DataFrame(rows)


def format_ci(low: float, high: float) -> str:
    return f"[{low:.3f}, {high:.3f}]"


def table_4() -> pd.DataFrame:
    kaya = pd.read_csv(ANALYSIS / "kaya_lmdi_country.csv")
    fixed = pd.read_csv(ANALYSIS / "panel_fixed_effects_results.csv")
    gamm = json.loads((ANALYSIS / "gamm_summary.json").read_text(encoding="utf-8"))
    rows: list[dict[str, object]] = []
    component_names = {
        "affluence_contribution": "Affluence dominant",
        "energy_intensity_contribution": "Energy intensity dominant",
        "carbon_intensity_contribution": "Carbon intensity dominant",
    }
    counts = kaya["dominant_absolute_component"].value_counts()
    for component, name in component_names.items():
        rows.append(
            {
                "Domain": "Kaya LMDI",
                "Model or term": name,
                "Estimate": int(counts.get(component, 0)),
                "95% CI": "",
                "P value": "",
                "n countries": len(kaya),
                "Interpretation": "Count of countries; accounting contribution, not mechanism",
            }
        )
    selected = fixed[fixed["term"].isin(["log_co2_pc", "log_energy_pc", "log_gdp_pc", "fertility", "d_log_co2_pc", "d_log_energy_pc"])]
    for record in selected.itertuples():
        rows.append(
            {
                "Domain": "Panel association",
                "Model or term": f"{record.model.replace('_', ' ')} | {record.term}",
                "Estimate": f"{record.estimate:.3f}",
                "95% CI": format_ci(record.ci_low, record.ci_high),
                "P value": f"{record.p_value:.3g}",
                "n countries": int(record.n_countries),
                "Interpretation": "Country-clustered ecological association",
            }
        )
    rows.append(
        {
            "Domain": "GAMM",
            "Model or term": "Joint exposure smooths versus reduced model",
            "Estimate": f"LR={gamm['exposure_smooth_likelihood_ratio']:.2f}; df={gamm['exposure_smooth_degrees_of_freedom']}",
            "95% CI": "",
            "P value": f"{gamm['exposure_smooth_p_value']:.3g}",
            "n countries": int(gamm["n_countries"]),
            "Interpretation": "Nonlinear associational fit; random country intercept",
        }
    )
    return pd.DataFrame(rows)


def table_5() -> pd.DataFrame:
    mixture = json.loads((ANALYSIS / "trajectory_mixture_summary.json").read_text(encoding="utf-8"))
    assignments = pd.read_csv(ANALYSIS / "trajectory_mixture_assignments.csv")
    moran = pd.read_csv(ANALYSIS / "spatial_diagnostics.csv")
    models = pd.read_csv(ANALYSIS / "spatial_model_results.csv")
    rows: list[dict[str, object]] = [
        {
            "Domain": "Gaussian mixture",
            "Metric or term": "Selected class count",
            "Estimate": int(mixture["selected_classes"]),
            "P value": "",
            "n": len(assignments),
            "Interpretation": f"Silhouette={mixture['selected_silhouette']:.3f}; weak separation",
        },
        {
            "Domain": "Gaussian mixture",
            "Metric or term": "Agreement with rule states",
            "Estimate": f"ARI={mixture['adjusted_rand_index']:.3f}; NMI={mixture['normalized_mutual_information']:.3f}",
            "P value": "",
            "n": len(assignments),
            "Interpretation": "Modest correspondence; latent classes are exploratory",
        },
    ]
    for mixture_class, frame in assignments.groupby("mixture_class"):
        rows.append(
            {
                "Domain": "Gaussian mixture",
                "Metric or term": f"Class {int(mixture_class)} size; median assignment probability",
                "Estimate": f"{len(frame)}; {frame['mixture_max_probability'].median():.3f}",
                "P value": "",
                "n": len(frame),
                "Interpretation": "Posterior assignment summary",
            }
        )
    for record in moran.itertuples():
        rows.append(
            {
                "Domain": "Spatial clustering",
                "Metric or term": f"Moran I | {record.variable.replace('_', ' ')}",
                "Estimate": f"{record.morans_i:.3f}",
                "P value": f"{record.permutation_p_value:.3g}",
                "n": 138,
                "Interpretation": "Global spatial autocorrelation; 999 permutations",
            }
        )
    retain = models[
        models["term"].isin(
            [
                "co2_fitted_log_change",
                "energy_fitted_log_change",
                "W_under5_log_change",
                "lambda",
            ]
        )
    ]
    for record in retain.itertuples():
        rows.append(
            {
                "Domain": "Spatial model",
                "Metric or term": f"{record.model.replace('_', ' ')} | {record.term}",
                "Estimate": f"{record.estimate:.3f} [{record.estimate - 1.96 * record.standard_error:.3f}, {record.estimate + 1.96 * record.standard_error:.3f}]",
                "P value": f"{record.p_value:.3g}",
                "n": int(record.n_countries),
                "Interpretation": "Ecological spatial association",
            }
        )
    return pd.DataFrame(rows)


def table_6() -> pd.DataFrame:
    gate = json.loads((ANALYSIS / "causal_policy_identification_gate.json").read_text(encoding="utf-8"))
    post = pd.read_csv(ANALYSIS / "causal_policy_post_summary.csv")
    rows: list[dict[str, object]] = [
        {
            "Gate or diagnostic": "Eligible treated countries",
            "Observed": gate["n_eligible_treated_countries"],
            "Criterion": ">=8",
            "Status": "PASS",
            "Claim consequence": "Design-size gate passed",
        },
        {
            "Gate or diagnostic": "Eligible units matched",
            "Observed": f"{gate['n_matched_treated_countries']}/{gate['n_eligible_treated_countries']}",
            "Criterion": "All",
            "Status": "PASS",
            "Claim consequence": "Coverage gate passed",
        },
        {
            "Gate or diagnostic": "Maximum absolute SMD",
            "Observed": f"{gate['max_absolute_standardized_mean_difference']:.3f}",
            "Criterion": "<=0.25",
            "Status": "FAIL",
            "Claim consequence": "Balance inadequate",
        },
        {
            "Gate or diagnostic": "Joint primary pretrend test",
            "Observed": f"p={gate['primary_pretrend_joint_test']['p_value']:.4f}",
            "Criterion": "p>=0.05",
            "Status": "FAIL",
            "Claim consequence": "Parallel-trends evidence inadequate",
        },
        {
            "Gate or diagnostic": "Identification decision",
            "Observed": gate["status"],
            "Criterion": "All gates pass",
            "Status": "FAIL",
            "Claim consequence": "No causal policy-effect claim permitted",
        },
    ]
    outcome_names = {
        "log_co2_pc": "CO2e/person",
        "log_energy_pc": "Energy/person",
        "log_under5": "Under-5 mortality",
    }
    for record in post.itertuples():
        rows.append(
            {
                "Gate or diagnostic": f"Diagnostic event-years 0-5 | {outcome_names[record.outcome]}",
                "Observed": f"{record.average_event_0_to_5_log_effect:.3f} [{record.ci_low:.3f}, {record.ci_high:.3f}]",
                "Criterion": "Not an identification gate",
                "Status": "DIAGNOSTIC",
                "Claim consequence": "Report descriptively only; gate status governs",
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    payloads = {
        "Table_1_trajectory_states_uncertainty.csv": table_1(),
        "Table_2_benchmark_time_validation.csv": table_2(),
        "Table_3_simulation_recovery.csv": table_3(),
        "Table_4_kaya_panel_gamm.csv": table_4(),
        "Table_5_mixture_spatial.csv": table_5(),
        "Table_6_policy_identification_gate.csv": table_6(),
    }
    for name, frame in payloads.items():
        frame.to_csv(TABLES / name, index=False)
    notes = {
        "Table 1": "Fitted changes are derived from BIC-selected linear or one-breakpoint log trajectories. Values are median [IQR]. Practical stability is within +/-5% fitted change. Bootstrap probabilities use 400 paired circular residual-block resamples of length four years.",
        "Table 2": "Agreement is calculated against the 1990-2023 segmented-state classification. The early-versus-late split row reports direct agreement between the 1990-2006 and 2007-2023 states; its Window column retains the full 1990-2023 span for bookkeeping.",
        "Table 3": "Each scenario contains 300 paired carbon-energy simulations. Accuracy refers to nine-state joint classification. Breakpoint metrics pool 600 dimension-specific trajectories per scenario.",
        "Table 4": "Kaya LMDI is an exact accounting identity. Panel and GAMM results are ecological associations, with country-clustered standard errors for panel models. Strong residual serial dependence precludes causal interpretation.",
        "Table 5": "Gaussian-mixture classes are exploratory. Spatial weights form a connected, symmetric four-nearest-neighbour plus minimum-spanning-tree great-circle graph and are row standardized. Spatial results are noncausal.",
        "Table 6": "The matched group-time DID uses ten national adoption cases, five not-yet/never-treated controls per case and 1,999 treated-country bootstrap resamples. Because balance and pretrend criteria failed, post-adoption contrasts are design diagnostics only.",
    }
    (TABLES / "table_notes.json").write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
