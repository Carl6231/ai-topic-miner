#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from string import ascii_uppercase

import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports" / "manuscript_package_v13_method_revision"
ANALYSIS = PACKAGE / "analysis"
FIGURES = PACKAGE / "figures"
NATURAL_EARTH = ROOT / "data" / "raw" / "natural_earth" / "ne_10m_admin_0_countries.zip"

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
STATE_SHORT = {
    state: f"{state.split()[1][0].upper()}{state.split()[-1][0].upper()}"
    for state in STATE_ORDER
}
STATE_SHORT.update(
    {
        "CO2 decline | energy decline": "D/D",
        "CO2 decline | energy stable": "D/S",
        "CO2 decline | energy rise": "D/R",
        "CO2 stable | energy decline": "S/D",
        "CO2 stable | energy stable": "S/S",
        "CO2 stable | energy rise": "S/R",
        "CO2 rise | energy decline": "R/D",
        "CO2 rise | energy stable": "R/S",
        "CO2 rise | energy rise": "R/R",
    }
)
STATE_COLORS = {"decline": "#0072B2", "stable": "#7F7F7F", "rise": "#D55E00"}
CLASS_COLORS = {1: "#0072B2", 2: "#E69F00", 3: "#009E73"}
METHOD_COLORS = {
    "segmented": "#0072B2",
    "endpoint": "#E69F00",
    "five_year_mean": "#009E73",
    "theil_sen": "#CC79A7",
}

MODEL_LABELS = {
    "two_way_fe_core": "Core two-way fixed-effects model",
    "two_way_fe_adjusted": "Adjusted two-way fixed-effects model",
    "first_difference": "First-difference model",
    "spatial_lag_ml": "Spatial-lag model",
    "spatial_error_ml": "Spatial-error model",
}
TERM_LABELS = {
    "log_co2_pc": "log CO₂e per capita",
    "log_energy_pc": "log energy use per capita",
    "log_gdp_pc": "log GDP per capita",
    "fertility": "fertility rate",
    "d_log_co2_pc": "Δ log CO₂e per capita",
    "d_log_energy_pc": "Δ log energy use per capita",
    "co2_fitted_log_change": "fitted log change in CO₂e",
    "energy_fitted_log_change": "fitted log change in energy use",
    "W_under5_log_change": "spatially lagged log change in under-five mortality",
    "lambda": "dependence parameter (λ)",
}
SCENARIO_LABELS = {
    "low_noise_complete": "Low noise, complete data",
    "low_noise_10pct_missing": "Low noise, 10% missingness",
    "medium_noise_complete": "Moderate noise, complete data",
    "medium_noise_10pct_missing": "Moderate noise, 10% missingness",
    "high_noise_complete": "High noise, complete data",
    "high_noise_20pct_missing": "High noise, 20% missingness",
}


def read_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(ANALYSIS / name)


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8.5,
            "axes.titlesize": 10,
            "axes.titleweight": "bold",
            "axes.labelsize": 8.5,
            "xtick.labelsize": 7.5,
            "ytick.labelsize": 7.5,
            "legend.fontsize": 7.5,
            "figure.titlesize": 15,
            "figure.titleweight": "bold",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": "#D9D9D9",
            "grid.alpha": 0.55,
            "grid.linewidth": 0.55,
            "savefig.bbox": "tight",
        }
    )


def label_panels(axes: np.ndarray) -> None:
    for letter, ax in zip(ascii_uppercase, axes.flat, strict=False):
        ax.text(
            -0.13,
            1.08,
            letter,
            transform=ax.transAxes,
            fontsize=12,
            fontweight="bold",
            ha="left",
            va="top",
        )


def save_figure(fig: plt.Figure, stem: str) -> list[Path]:
    FIGURES.mkdir(parents=True, exist_ok=True)
    paths = [FIGURES / f"{stem}.png", FIGURES / f"{stem}.pdf"]
    fig.savefig(paths[0], dpi=300, facecolor="white")
    fig.savefig(paths[1], facecolor="white")
    plt.close(fig)
    return paths


def heatmap(
    ax: plt.Axes,
    table: pd.DataFrame,
    title: str,
    cmap: str = "Blues",
    fmt: str = ".0f",
) -> None:
    values = table.to_numpy(float)
    image = ax.imshow(values, cmap=cmap, aspect="auto")
    threshold = np.nanmax(values) * 0.55 if values.size else 0
    for row in range(values.shape[0]):
        for column in range(values.shape[1]):
            value = values[row, column]
            ax.text(
                column,
                row,
                format(value, fmt),
                ha="center",
                va="center",
                fontsize=6.7,
                color="white" if value > threshold else "#222222",
            )
    ax.set_xticks(range(len(table.columns)), table.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(table.index)), table.index)
    ax.set_title(title)
    ax.grid(False)
    ax.figure.colorbar(image, ax=ax, fraction=0.035, pad=0.02)


def normalized_state_paths(
    ax: plt.Axes,
    panel: pd.DataFrame,
    audit: pd.DataFrame,
    value: str,
    state_column: str,
    title: str,
) -> None:
    wide = panel.pivot(index="country_code", columns="year", values=value)
    log_ratio = wide.sub(wide[1990], axis=0)
    for state in ["decline", "stable", "rise"]:
        codes = audit.loc[audit[state_column].eq(state), "country_code"]
        group = log_ratio.reindex(codes)
        median = group.median(axis=0)
        low = group.quantile(0.25, axis=0)
        high = group.quantile(0.75, axis=0)
        ax.plot(median.index, np.expm1(median) * 100, color=STATE_COLORS[state], lw=2, label=f"{state} (n={len(codes)})")
        ax.fill_between(median.index, np.expm1(low) * 100, np.expm1(high) * 100, color=STATE_COLORS[state], alpha=0.13)
    ax.axhline(0, color="#555555", lw=0.8)
    ax.set_xlim(1990, 2023)
    ax.set_ylabel("Change from 1990 (%)\nmedian and IQR")
    ax.set_title(title)
    ax.legend(frameon=False, ncol=3, loc="best")


def figure_1() -> list[Path]:
    audit = read_csv("trajectory_audit.csv")
    panel = read_csv("annual_panel_analysis.csv")
    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Annual trajectories, breakpoints and practical stability", y=0.995)
    normalized_state_paths(axes[0, 0], panel, audit, "log_co2_pc", "co2_state", "Annual per-capita CO₂e trajectories")
    normalized_state_paths(axes[0, 1], panel, audit, "log_energy_pc", "energy_state", "Annual energy-use trajectories")

    ax = axes[1, 0]
    models = pd.DataFrame(
        {
            "CO2e": audit["co2_model"].value_counts(),
            "Energy": audit["energy_model"].value_counts(),
        }
    ).fillna(0).reindex(["linear", "segmented"])
    x = np.arange(len(models.index))
    ax.bar(x - 0.18, models["CO2e"], 0.36, label="CO₂e", color="#0072B2")
    ax.bar(x + 0.18, models["Energy"], 0.36, label="Energy", color="#E69F00")
    ax.set_xticks(x, ["Linear", "One breakpoint"])
    ax.set_ylabel("Countries")
    ax.set_title("BIC-selected trajectory form")
    ax.legend(frameon=False)

    ax = axes[1, 1]
    carbon_breaks = audit["co2_breakpoint_year"].dropna()
    energy_breaks = audit["energy_breakpoint_year"].dropna()
    bins = np.arange(1997.5, 2017.6, 2)
    ax.hist(carbon_breaks, bins=bins, alpha=0.65, color="#0072B2", label=f"CO₂e (n={len(carbon_breaks)})")
    ax.hist(energy_breaks, bins=bins, alpha=0.55, color="#E69F00", label=f"Energy (n={len(energy_breaks)})")
    ax.set_xlabel("Estimated breakpoint year")
    ax.set_ylabel("Countries")
    ax.set_title("Distribution of selected breakpoints")
    ax.legend(frameon=False)

    for ax, column, title, color in [
        (axes[2, 0], "co2_shape", "CO₂e trajectory shapes", "#0072B2"),
        (axes[2, 1], "energy_shape", "Energy trajectory shapes", "#E69F00"),
    ]:
        counts = audit[column].value_counts().sort_values()
        ax.barh(counts.index.str.replace("_", " "), counts.values, color=color, alpha=0.78)
        for y, value in enumerate(counts.values):
            ax.text(value + 0.5, y, str(value), va="center", fontsize=7)
        ax.set_xlabel("Countries")
        ax.set_title(title)

    ax = axes[3, 0]
    magnitude = pd.crosstab(audit["co2_state"], audit["co2_magnitude"]).reindex(
        index=["decline", "stable", "rise"], columns=["stable", "small", "moderate", "large"], fill_value=0
    )
    heatmap(ax, magnitude, "CO₂e direction and fitted change magnitude")

    ax = axes[3, 1]
    joint = pd.crosstab(audit["energy_state"], audit["co2_state"]).reindex(
        index=["decline", "stable", "rise"], columns=["decline", "stable", "rise"], fill_value=0
    )
    heatmap(ax, joint, "Nine-state joint classification")
    ax.set_xlabel("CO₂e state")
    ax.set_ylabel("Energy state")
    label_panels(axes)
    fig.text(0.5, 0.006, "Lines are medians and shaded bands are IQRs. Near-stability is an a priori ±5% fitted-change band. Breakpoints require a BIC improvement of ≥6 and ≥8 observations per segment.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.022, 1, 0.98), h_pad=2.5, w_pad=2.0)
    return save_figure(fig, "Figure_1_annual_trajectories_breakpoints")


def benchmark_confusion(classifications: pd.DataFrame, method: str) -> pd.DataFrame:
    table = pd.crosstab(classifications["segmented"], classifications[method])
    table = table.reindex(index=STATE_ORDER, columns=STATE_ORDER, fill_value=0)
    table.index = [STATE_SHORT[value] for value in table.index]
    table.columns = [STATE_SHORT[value] for value in table.columns]
    return table


def figure_2() -> list[Path]:
    bootstrap = read_csv("bootstrap_membership.csv")
    agreement = read_csv("benchmark_agreement.csv")
    classifications = read_csv("benchmark_classifications.csv")
    time_summary = read_csv("time_validation_summary.csv")
    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Bootstrap uncertainty, method agreement and time stability", y=0.995)

    ax = axes[0, 0]
    ax.hist(bootstrap["bootstrap_top_probability"], bins=np.linspace(0, 1, 21), color="#0072B2", alpha=0.78)
    ax.axvline(0.70, color="#D55E00", ls="--", lw=1.2, label="0.70 review threshold")
    ax.set_xlabel("Largest block-bootstrap state probability")
    ax.set_ylabel("Countries")
    ax.set_title("Membership certainty across 400 paired block resamples")
    ax.legend(frameon=False)

    ax = axes[0, 1]
    ax.hist(bootstrap["bootstrap_normalized_entropy"], bins=np.linspace(0, 1, 21), color="#009E73", alpha=0.78)
    ax.set_xlabel("Normalized membership entropy")
    ax.set_ylabel("Countries")
    ax.set_title("Most countries were concentrated in one bootstrap state")

    ax = axes[1, 0]
    groups = [
        bootstrap.loc[bootstrap["main_joint_state"].eq(state), "bootstrap_top_probability"].to_numpy()
        for state in STATE_ORDER
    ]
    result = ax.boxplot(groups, patch_artist=True, showfliers=False)
    for patch in result["boxes"]:
        patch.set_facecolor("#56B4E9")
        patch.set_alpha(0.65)
    ax.set_xticks(range(1, 10), [STATE_SHORT[state] for state in STATE_ORDER])
    ax.set_ylim(0, 1.03)
    ax.set_ylabel("Largest bootstrap probability")
    ax.set_title("Uncertainty varied across the nine states")

    ax = axes[1, 1]
    x = np.arange(len(agreement))
    ax.bar(x - 0.18, agreement["agreement_percent"], 0.36, color="#0072B2", label="Agreement (%)")
    ax2 = ax.twinx()
    ax2.bar(x + 0.18, agreement["cohen_kappa"], 0.36, color="#E69F00", label="Cohen kappa")
    ax.set_xticks(x, ["Endpoint", "5-year mean", "Theil-Sen"])
    ax.set_ylim(0, 100)
    ax2.set_ylim(0, 1)
    ax.set_ylabel("Agreement (%)")
    ax2.set_ylabel("Cohen kappa")
    ax.set_title("Segmented method versus three benchmarks")
    ax.yaxis.label.set_color("#0072B2")
    ax.tick_params(axis="y", colors="#0072B2")
    ax2.yaxis.label.set_color("#B66F00")
    ax2.tick_params(axis="y", colors="#B66F00")

    for ax, method, title in [
        (axes[2, 0], "endpoint", "Segmented versus endpoint"),
        (axes[2, 1], "five_year_mean", "Segmented versus five-year means"),
        (axes[3, 0], "theil_sen", "Segmented versus Theil-Sen"),
    ]:
        heatmap(ax, benchmark_confusion(classifications, method), title)
        ax.set_xlabel("Benchmark state")
        ax.set_ylabel("Segmented state")

    ax = axes[3, 1]
    labels = [
        "Early versus\nlate split" if row.window == "early_vs_late_split" else f"{int(row.start_year)}–{int(row.end_year)}"
        for row in time_summary.itertuples(index=False)
    ]
    values = time_summary["agreement_with_full_percent"].to_numpy()
    x = np.arange(len(labels))
    ax.plot(x, values, color="#CC79A7", marker="o", lw=1.8)
    ax.axhline(80, color="#777777", ls="--", lw=0.8)
    ax.set_xticks(x, labels, rotation=42, ha="right")
    ax.set_ylim(0, 100)
    ax.set_ylabel("Agreement with 1990-2023 state (%)")
    ax.set_title("States were window-dependent, not permanent country traits")
    label_panels(axes)
    fig.text(0.5, 0.006, "D, S and R denote decline, stable and rise for CO₂e and energy, respectively. Bootstrap resampling preserves paired residual blocks of length four years.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.028, 1, 0.98), h_pad=2.5, w_pad=2.2)
    return save_figure(fig, "Figure_2_uncertainty_benchmarks_time_validation")


def figure_3() -> list[Path]:
    summary = read_csv("simulation_recovery_summary.csv")
    scenario_order = [
        "low_noise_complete",
        "low_noise_10pct_missing",
        "medium_noise_complete",
        "medium_noise_10pct_missing",
        "high_noise_complete",
        "high_noise_20pct_missing",
    ]
    methods = ["endpoint", "five_year_mean", "segmented", "theil_sen"]
    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Simulation recovery across noise and missingness", y=0.995)
    for ax, scenario in zip(axes.flat[:6], scenario_order, strict=True):
        frame = summary[summary["scenario"].eq(scenario)].set_index("method").reindex(methods)
        x = np.arange(len(methods))
        ax.bar(x - 0.18, frame["accuracy"], 0.36, color=[METHOD_COLORS[m] for m in methods], alpha=0.82)
        ax.bar(x + 0.18, frame["macro_f1"], 0.36, color=[METHOD_COLORS[m] for m in methods], alpha=0.38, hatch="//")
        ax.set_xticks(x, ["Endpoint", "5-year", "Segmented", "Theil-Sen"])
        ax.set_ylim(0, 1)
        ax.set_ylabel("Recovery metric")
        ax.set_title(SCENARIO_LABELS[scenario])
        ax.legend(
            handles=[mpl.patches.Patch(facecolor="#777777", label="Accuracy"), mpl.patches.Patch(facecolor="#BBBBBB", hatch="//", label="Macro F1")],
            frameon=False,
            loc="lower left",
        )

    ax = axes[3, 0]
    breaks = summary[summary["method"].eq("segmented")].set_index("scenario").reindex(scenario_order)
    x = np.arange(len(breaks))
    ax.plot(x, breaks["breakpoint_sensitivity"], marker="o", color="#0072B2", label="Sensitivity")
    ax.plot(x, breaks["breakpoint_positive_predictive_value"], marker="s", ls="--", color="#D55E00", label="Positive predictive value")
    scenario_ticks = [
        "Low noise\ncomplete",
        "Low noise\n10% missing",
        "Moderate noise\ncomplete",
        "Moderate noise\n10% missing",
        "High noise\ncomplete",
        "High noise\n20% missing",
    ]
    ax.set_xticks(x, scenario_ticks, rotation=25, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Breakpoint detection metric")
    ax.set_title("Breakpoint detection remained sensitive but imperfect")
    ax.legend(frameon=False)

    ax = axes[3, 1]
    ax.bar(x, breaks["median_absolute_breakpoint_year_error"], color="#009E73", alpha=0.8)
    ax.set_xticks(x, scenario_ticks, rotation=25, ha="right")
    ax.set_ylabel("Median absolute error (years)")
    ax.set_title("Detected breakpoint timing error")
    label_panels(axes)
    fig.text(0.5, 0.006, "Each scenario contains 300 paired carbon-energy simulations. The segmented approach is retained for shape and breakpoint description; it was not uniformly the most accurate net-state classifier.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.025, 1, 0.98), h_pad=2.5, w_pad=2.0)
    return save_figure(fig, "Figure_3_simulation_recovery")


def figure_4() -> list[Path]:
    kaya = read_csv("kaya_lmdi_country.csv")
    kaya_summary = read_csv("kaya_lmdi_summary.csv")
    fixed = read_csv("panel_fixed_effects_results.csv")
    diagnostics = read_csv("panel_model_diagnostics.csv")
    curves = read_csv("gamm_partial_curves.csv")
    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Kaya decomposition, panel associations and nonlinear smooths", y=0.995)

    ax = axes[0, 0]
    counts = kaya["dominant_absolute_component"].value_counts().reindex(
        [
            "affluence_contribution",
            "energy_intensity_contribution",
            "carbon_intensity_contribution",
        ],
        fill_value=0,
    )
    bars = ax.bar(["Affluence", "Energy intensity", "Carbon intensity"], counts.values, color=["#E69F00", "#0072B2", "#009E73"], alpha=0.82)
    for bar, value in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 1, str(value), ha="center")
    ax.set_ylabel("Countries")
    ax.set_title("Dominant absolute Kaya contribution")

    ax = axes[0, 1]
    columns = ["affluence_contribution", "energy_intensity_contribution", "carbon_intensity_contribution"]
    result = ax.boxplot([kaya[column] for column in columns], tick_labels=["Affluence", "Energy\nintensity", "Carbon\nintensity"], patch_artist=True, showfliers=False)
    for patch, color in zip(result["boxes"], ["#E69F00", "#0072B2", "#009E73"]):
        patch.set_facecolor(color); patch.set_alpha(0.62)
    ax.axhline(0, color="#555555", lw=0.8)
    ax.set_ylabel("LMDI contribution to CO₂e per-capita change")
    ax.set_title("Country-level Kaya contribution distributions")

    ax = axes[1, 0]
    ax.scatter(kaya["observed_co2_pc_change"], kaya["reconstructed_change"], color="#0072B2", alpha=0.65, s=25)
    limits = [min(kaya["observed_co2_pc_change"].min(), kaya["reconstructed_change"].min()), max(kaya["observed_co2_pc_change"].max(), kaya["reconstructed_change"].max())]
    ax.plot(limits, limits, color="#D55E00", ls="--")
    ax.set_xlabel("Observed change")
    ax.set_ylabel("Kaya reconstructed change")
    closure_error = kaya["closure_error"].abs().max()
    exponent = int(np.floor(np.log10(closure_error))) if closure_error else 0
    mantissa = closure_error / 10**exponent if closure_error else 0
    ax.set_title(f"Exact LMDI closure (maximum error {mantissa:.1f} × 10$^{{{exponent}}}$)")

    ax = axes[1, 1]
    components = ["affluence_contribution_median", "energy_intensity_contribution_median", "carbon_intensity_contribution_median"]
    matrix = kaya_summary.set_index("main_joint_state").reindex(STATE_ORDER)[components]
    matrix.index = [STATE_SHORT[state] for state in matrix.index]
    matrix.columns = ["Affluence", "Energy intensity", "Carbon intensity"]
    heatmap(ax, matrix, "Median Kaya contributions by joint state", cmap="PuOr_r", fmt=".1f")

    ax = axes[2, 0]
    forest = fixed[fixed["term"].isin(["log_co2_pc", "log_energy_pc", "log_gdp_pc", "fertility", "d_log_co2_pc", "d_log_energy_pc"])].copy()
    forest["label"] = [
        f"{MODEL_LABELS[model]}: {TERM_LABELS[term]}"
        for model, term in zip(forest["model"], forest["term"], strict=True)
    ]
    y = np.arange(len(forest))
    ax.errorbar(forest["estimate"], y, xerr=[forest["estimate"] - forest["ci_low"], forest["ci_high"] - forest["estimate"]], fmt="o", color="#0072B2", capsize=3)
    ax.axvline(0, color="#555555", lw=0.8)
    ax.set_yticks(y, forest["label"])
    ax.set_xlabel("Coefficient (95% cluster-robust CI)")
    ax.set_title("Two-way fixed effects and first differences")

    ax = axes[2, 1]
    diag = diagnostics[diagnostics["diagnostic"].isin(["within_r_squared", "median_country_residual_lag1_correlation"])].copy()
    pivot = diag.pivot(index="model", columns="diagnostic", values="value")
    x = np.arange(len(pivot))
    ax.bar(x - 0.18, pivot["within_r_squared"], 0.36, color="#009E73", label="Within R²")
    ax.bar(x + 0.18, pivot["median_country_residual_lag1_correlation"], 0.36, color="#D55E00", label="Median residual lag-1 correlation")
    ax.set_xticks(x, [MODEL_LABELS[value] for value in pivot.index], rotation=20, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_title("Panel diagnostics show strong serial dependence", pad=28)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)

    for ax, exposure, title, color in [
        (axes[3, 0], "log_co2_pc", "GAMM partial association: CO₂e per capita", "#0072B2"),
        (axes[3, 1], "log_energy_pc", "GAMM partial association: energy use", "#E69F00"),
    ]:
        frame = curves[curves["exposure"].eq(exposure)]
        ax.plot(frame["exposure_original_value"], frame["predicted_under5"], color=color, lw=2)
        ax.set_xscale("log")
        ax.set_xlabel("Exposure level (log-scaled original units)")
        ax.set_ylabel("Predicted under-5 mortality")
        ax.set_title(title)
    label_panels(axes)
    fig.text(0.5, 0.006, "Kaya LMDI is an exact accounting decomposition, not a mechanism. Panel and GAMM estimates are ecological associations; severe residual serial correlation and other diagnostics preclude causal interpretation.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.025, 1, 0.98), h_pad=2.5, w_pad=2.3)
    return save_figure(fig, "Figure_4_kaya_panel_gamm")


def figure_5() -> list[Path]:
    selection = read_csv("trajectory_mixture_selection.csv")
    assignments = read_csv("trajectory_mixture_assignments.csv")
    profiles = read_csv("trajectory_mixture_profiles.csv")
    spatial = read_csv("spatial_country_coordinates.csv")
    spatial_diag = read_csv("spatial_diagnostics.csv")
    spatial_models = read_csv("spatial_model_results.csv")
    spatial_meta = json.loads((ANALYSIS / "spatial_model_metadata.json").read_text())
    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Latent trajectory structure and spatial dependence", y=0.995)

    ax = axes[0, 0]
    ax.plot(selection["n_classes"], selection["bic"], marker="o", color="#0072B2", label="BIC")
    ax.plot(selection["n_classes"], selection["aic"], marker="s", ls="--", color="#E69F00", label="AIC")
    ineligible = selection[~selection["eligible"]]
    ax.scatter(ineligible["n_classes"], ineligible["bic"], marker="x", color="#D55E00", s=65, label="Ineligible: minimum class size <5")
    ax.set_xlabel("Gaussian-mixture classes")
    ax.set_ylabel("Information criterion")
    ax.set_title("Three classes selected among eligible solutions")
    ax.legend(frameon=False)

    ax = axes[0, 1]
    counts = assignments["mixture_class"].value_counts().sort_index()
    x = np.arange(len(counts))
    ax.bar(x, counts.values, color=[CLASS_COLORS[i] for i in counts.index], alpha=0.8)
    ax.set_xticks(x, [f"Class {i}" for i in counts.index])
    ax.set_ylabel("Countries")
    ax2 = ax.twinx()
    medians = assignments.groupby("mixture_class")["mixture_max_probability"].median().reindex(counts.index)
    ax2.plot(x, medians, color="#000000", marker="o", label="Median max probability")
    ax2.set_ylim(0, 1.05)
    ax2.set_ylabel("Median assignment probability")
    ax.set_title("Class size and assignment certainty")

    for ax, column, title in [
        (axes[1, 0], "median_carbon_log_ratio", "Class median CO₂e per-capita paths"),
        (axes[1, 1], "median_energy_log_ratio", "Class median energy-use paths"),
    ]:
        for mixture_class, frame in profiles.groupby("mixture_class"):
            ax.plot(frame["year"], np.expm1(frame[column]) * 100, color=CLASS_COLORS[int(mixture_class)], lw=2, label=f"Class {mixture_class} (n={int(frame['n_countries'].iloc[0])})")
        ax.axhline(0, color="#555555", lw=0.8)
        ax.set_xlim(1990, 2023)
        ax.set_ylabel("Median change from 1990 (%)")
        ax.set_title(title)
        ax.legend(frameon=False)

    ax = axes[2, 0]
    cross = pd.crosstab(assignments["main_joint_state"], assignments["mixture_class"]).reindex(index=STATE_ORDER, columns=[1, 2, 3], fill_value=0)
    cross.index = [STATE_SHORT[state] for state in cross.index]
    cross.columns = [f"Class {value}" for value in cross.columns]
    heatmap(ax, cross, "Rule states versus latent classes")

    ax = axes[2, 1]
    world = gpd.read_file(f"zip://{NATURAL_EARTH}")
    world.plot(ax=ax, color="#F5F5F5", edgecolor="#B0B0B0", linewidth=0.35)
    points = ax.scatter(spatial["longitude"], spatial["latitude"], c=spatial["under5_log_change"], cmap="viridis_r", s=24, edgecolor="white", linewidth=0.3)
    ax.set_xlim(-180, 180); ax.set_ylim(-60, 90)
    ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
    ax.set_title("Spatial pattern of log under-5 mortality change")
    ax.figure.colorbar(points, ax=ax, fraction=0.035, pad=0.02, label="Log change")

    ax = axes[3, 0]
    names = ["Under-five", "CO₂e", "Energy"]
    bars = ax.bar(names, spatial_diag["morans_i"], color=["#0072B2", "#D55E00", "#E69F00"], alpha=0.82)
    for bar, value, p in zip(bars, spatial_diag["morans_i"], spatial_diag["permutation_p_value"]):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.015, f"I = {value:.2f}\nP = {p:.3f}", ha="center", fontsize=7)
    ax.axhline(0, color="#555555", lw=0.8)
    ax.set_ylim(0, spatial_diag["morans_i"].max() + 0.08)
    ax.set_ylabel("Global Moran's I")
    ax.set_title("All three country-level changes were spatially clustered")

    ax = axes[3, 1]
    forest = spatial_models[
        spatial_models["term"].isin(["co2_fitted_log_change", "energy_fitted_log_change", "W_under5_log_change", "lambda"])
    ].copy()
    forest["label"] = [
        f"{MODEL_LABELS[model]}: {TERM_LABELS[term]}"
        for model, term in zip(forest["model"], forest["term"], strict=True)
    ]
    y = np.arange(len(forest))
    low = forest["estimate"] - 1.96 * forest["standard_error"]
    high = forest["estimate"] + 1.96 * forest["standard_error"]
    ax.errorbar(forest["estimate"], y, xerr=[forest["estimate"] - low, high - forest["estimate"]], fmt="o", color="#0072B2", capsize=3)
    ax.axvline(0, color="#555555", lw=0.8)
    ax.set_yticks(y, forest["label"])
    ax.set_xlabel("Spatial-model coefficient (95% CI)")
    residual_text = "; ".join(
        f"{MODEL_LABELS[row['model']]}: residual Moran's I = {row['residual_morans_i']:.2f}, P = {row['residual_permutation_p_value']:.3f}"
        for row in spatial_meta["residual_diagnostics"]
    )
    ax.set_title("Spatial dependence, not exposure coefficients, dominated")
    ax.text(0.01, -0.25, residual_text, transform=ax.transAxes, fontsize=7, color="#555555")
    label_panels(axes)
    fig.text(0.5, 0.006, "The three-class solution had weak separation (silhouette 0.089) and modest agreement with the rule classification. Spatial models use a connected symmetric four-nearest-neighbour graph augmented by a minimum-spanning tree.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.03, 1, 0.98), h_pad=2.7, w_pad=2.2)
    return save_figure(fig, "Figure_5_mixture_spatial")


def plot_event_study(ax: plt.Axes, frame: pd.DataFrame, title: str, color: str) -> None:
    frame = frame.sort_values("event_time")
    ax.fill_between(frame["event_time"], frame["ci_low"], frame["ci_high"], color=color, alpha=0.18)
    ax.plot(frame["event_time"], frame["estimate"], marker="o", color=color, lw=1.8)
    ax.axhline(0, color="#555555", lw=0.8)
    ax.axvline(-0.5, color="#777777", ls="--", lw=0.8)
    ax.set_xticks(range(-5, 6))
    ax.set_xlabel("Event year (reference year = −1)")
    ax.set_ylabel("Matched DID log difference (95% CI)")
    ax.set_title(title)


def figure_6() -> list[Path]:
    treated = read_csv("causal_policy_treated_units.csv")
    matches = read_csv("causal_policy_matches.csv")
    balance = read_csv("causal_policy_balance.csv")
    event = read_csv("causal_policy_event_study.csv")
    post = read_csv("causal_policy_post_summary.csv")
    gate = json.loads((ANALYSIS / "causal_policy_identification_gate.json").read_text())
    fig, axes = plt.subplots(4, 2, figsize=(13.5, 17.5))
    fig.suptitle("Carbon-pricing policy design and identification gate", y=0.995)

    ax = axes[0, 0]
    counts = treated["first_national_direct_pricing_year"].value_counts().sort_index()
    ax.bar(counts.index.astype(str), counts.values, color="#0072B2", alpha=0.8)
    ax.set_xlabel("Adoption cohort")
    ax.set_ylabel("Matched treated countries")
    ax.set_title("Eligible national policy-adoption cohorts")

    ax = axes[0, 1]
    codes = matches.groupby("treated_code")["standardized_distance"].median().sort_values().index
    groups = [matches.loc[matches["treated_code"].eq(code), "standardized_distance"] for code in codes]
    result = ax.boxplot(groups, tick_labels=codes, patch_artist=True, showfliers=False)
    for patch in result["boxes"]:
        patch.set_facecolor("#56B4E9"); patch.set_alpha(0.65)
    ax.set_ylabel("Standardized Euclidean distance")
    ax.set_title("Five nearest controls per treated country")

    ax = axes[1, 0]
    ordered = balance.sort_values("absolute_standardized_mean_difference")
    balance_labels = {
        "fertility": "Fertility rate",
        "log_energy_pc": "Log energy use per capita",
        "log_gdp_pc": "Log GDP per capita",
        "log_under5": "Log under-five mortality",
        "outcome_level": "Baseline outcome level",
        "outcome_slope": "Pre-adoption outcome trend",
    }
    colors = ["#D55E00" if value > 0.25 else "#009E73" for value in ordered["absolute_standardized_mean_difference"]]
    ax.barh([balance_labels[value] for value in ordered["covariate"]], ordered["standardized_mean_difference"], color=colors, alpha=0.82)
    ax.axvline(-0.25, color="#777777", ls="--"); ax.axvline(0.25, color="#777777", ls="--"); ax.axvline(0, color="#333333", lw=0.8)
    ax.set_xlabel("Standardized mean difference")
    ax.set_title("Matching failed the prespecified balance gate")

    for ax, outcome, title, color in [
        (axes[1, 1], "log_co2_pc", "Primary outcome: CO₂e per capita", "#0072B2"),
        (axes[2, 0], "log_energy_pc", "Secondary outcome: energy use", "#E69F00"),
        (axes[2, 1], "log_under5", "Exploratory outcome: under-5 mortality", "#009E73"),
    ]:
        plot_event_study(ax, event[event["outcome"].eq(outcome)], title, color)

    ax = axes[3, 0]
    labels = {"log_co2_pc": "CO₂e per capita", "log_energy_pc": "Energy use per capita", "log_under5": "Under-five mortality"}
    y = np.arange(len(post))
    ax.errorbar(post["average_event_0_to_5_log_effect"], y, xerr=[post["average_event_0_to_5_log_effect"] - post["ci_low"], post["ci_high"] - post["average_event_0_to_5_log_effect"]], fmt="o", color="#0072B2", capsize=3)
    ax.axvline(0, color="#555555", lw=0.8)
    ax.set_yticks(y, [labels[value] for value in post["outcome"]])
    ax.set_xlabel("Average event-year 0–5 log difference (95% CI)")
    ax.set_title("Post-adoption contrasts are diagnostics only")

    ax = axes[3, 1]
    ax.axis("off")
    gate_rows = [
        ["Treated countries", "≥ 8", str(gate["n_matched_treated_countries"])],
        ["Eligible units matched", "All", "All"],
        ["Controls per treated country", "5", "5"],
        ["Maximum |SMD|", "≤ 0.25", f"{gate['max_absolute_standardized_mean_difference']:.3f}"],
        ["Joint primary-outcome pretrend", "P ≥ 0.05", f"P = {gate['primary_pretrend_joint_test']['p_value']:.4f}"],
        ["Treatment and exposure rules", "Required", "Satisfied"],
    ]
    table = ax.table(
        cellText=gate_rows,
        colLabels=["Criterion", "Requirement", "Observed"],
        colWidths=[0.54, 0.22, 0.24],
        cellLoc="left",
        colLoc="left",
        bbox=[0.01, 0.25, 0.98, 0.64],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(7.5)
    for (row, column), cell in table.get_celld().items():
        cell.set_edgecolor("#B8B8B8")
        cell.set_linewidth(0.5)
        if row == 0:
            cell.set_facecolor("#E8EDF2")
            cell.set_text_props(weight="bold", color="#222222")
        else:
            cell.set_facecolor("#F8F8F8" if row % 2 else "white")
    ax.text(0.02, 0.17, "Decision: Not identified", transform=ax.transAxes, fontsize=10.5, fontweight="bold", color="#333333")
    ax.text(0.02, 0.07, "The balance and pretrend requirements were not met; no causal policy-effect claim is permitted.", transform=ax.transAxes, fontsize=7.8, color="#444444", wrap=True)
    ax.set_title("Prespecified identification decision")
    label_panels(axes)
    fig.text(0.5, 0.006, "Matched group-time DID uses ten national adoption cases, five not-yet/never-treated controls each, and 1,999 treated-country bootstrap resamples. EU/EEA exposure, policy reversals/suspensions and known subnational pre-exposure were excluded. Balance and pretrend gates failed.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.025, 1, 0.98), h_pad=2.6, w_pad=2.2)
    return save_figure(fig, "Figure_6_causal_policy_gate")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    configure_style()
    output_paths = []
    for builder in [figure_1, figure_2, figure_3, figure_4, figure_5, figure_6]:
        output_paths.extend(builder())
    legends = FIGURES / "figure_legends.md"
    legends.write_text(
        "# Figure legends\n\n"
        "**Figure 1. Annual trajectories, breakpoints and practical stability.** Annual country trajectories are summarized by fitted state; shaded bands are IQRs. A one-breakpoint log-linear model was selected only with at least six BIC units of improvement and at least eight observations per segment. Near-stability denotes fitted change within ±5%.\n\n"
        "**Figure 2. Bootstrap uncertainty, method agreement and time stability.** Membership probabilities use 400 paired circular moving-block residual bootstraps with four-year blocks. Confusion matrices compare the segmented method with endpoints, five-year endpoint means and Theil-Sen trends.\n\n"
        "**Figure 3. Simulation recovery across noise and missingness.** Each scenario contains 300 paired carbon-energy simulations. Bars show state-classification accuracy and macro F1; breakpoint panels show sensitivity, positive predictive value and timing error.\n\n"
        "**Figure 4. Kaya decomposition, panel associations and nonlinear smooths.** The Kaya identity is an exact LMDI accounting decomposition. Fixed-effects estimates use country-clustered standard errors. GAMM partial curves use cubic regression splines and country random intercepts; all are associational.\n\n"
        "**Figure 5. Latent trajectory structure and spatial dependence.** The eligible three-class Gaussian mixture was chosen by BIC under a minimum class-size rule. Spatial analyses use Natural Earth representative points and a connected symmetric four-nearest-neighbour plus minimum-spanning-tree great-circle graph.\n\n"
        "**Figure 6. Carbon-pricing policy design and identification gate.** The matched group-time DID design includes national adoption cohorts with five pre- and five post-policy years. EU/EEA exposure, policy reversals or suspensions, and known subnational pre-exposure are excluded. The prespecified balance and joint-pretrend gates failed, so displayed contrasts are diagnostics and not causal effects.\n",
        encoding="utf-8",
    )
    output_paths.append(legends)
    manifest = {
        "figure_count": 6,
        "panels_per_figure": 8,
        "formats": ["PNG 300 dpi", "vector PDF"],
        "color_palette": "Okabe-Ito and grayscale-redundant encodings",
        "files": [
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in output_paths
        ],
    }
    (FIGURES / "figure_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
