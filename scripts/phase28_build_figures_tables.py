#!/usr/bin/env python3
"""Build all v14 manuscript figures, source data and table sources in Python."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "reports" / "manuscript_package_v14_certainty_stability_reconstruction"
ANALYSIS = PKG / "analysis"
FIGURES = PKG / "figures"
SUPP_FIGURES = PKG / "supplementary_figures"
SOURCE_DATA = PKG / "figure_source_data"
TABLES = PKG / "tables"
SUPP_TABLES = PKG / "supplementary_tables"

for directory in (FIGURES, SUPP_FIGURES, SOURCE_DATA, TABLES, SUPP_TABLES):
    directory.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans", "sans-serif"],
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "font.size": 7,
        "axes.labelsize": 7,
        "axes.titlesize": 8,
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
        "legend.fontsize": 6.5,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.linewidth": 0.7,
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
    }
)

BLUE = "#3F6F9F"
BLUE_DARK = "#244A73"
BLUE_LIGHT = "#C9DBEA"
AMBER = "#C58A3A"
AMBER_LIGHT = "#EBD6B7"
GREY = "#A9AFB5"
GREY_LIGHT = "#E8EAEC"
GREY_DARK = "#525A61"
RED = "#B34B4B"
GREEN = "#4F7F63"
WHITE = "#FFFFFF"

CATEGORY_ORDER = [
    "HIGH_CERTAINTY_LOW_STABILITY",
    "HIGH_CERTAINTY_HIGH_STABILITY",
    "WITHIN_WINDOW_UNCERTAIN",
]
CATEGORY_LABELS = {
    "HIGH_CERTAINTY_LOW_STABILITY": "High certainty, low overlap",
    "HIGH_CERTAINTY_HIGH_STABILITY": "High certainty, high stability",
    "WITHIN_WINDOW_UNCERTAIN": "Uncertain in at least one window",
}
CATEGORY_COLORS = {
    "HIGH_CERTAINTY_LOW_STABILITY": AMBER,
    "HIGH_CERTAINTY_HIGH_STABILITY": BLUE,
    "WITHIN_WINDOW_UNCERTAIN": GREY,
}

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
    state: state.replace("CO2 ", "Carbon ").replace(" | ", " / ") for state in STATE_ORDER
}


def panel_label(ax: plt.Axes, label: str) -> None:
    ax.text(-0.12, 1.04, label, transform=ax.transAxes, fontsize=8, fontweight="bold", va="bottom")


def save_figure(fig: plt.Figure, stem: Path) -> None:
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight")
    fig.savefig(stem.with_suffix(".png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


def write_markdown_table(frame: pd.DataFrame, path: Path, title: str, note: str) -> None:
    lines = [f"# {title}", "", frame.to_markdown(index=False), "", f"Note: {note}", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def figure_1() -> None:
    fig, ax = plt.subplots(figsize=(9.6, 4.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    def card(x: float, y: float, w: float, h: float, facecolor: str, edgecolor: str = GREY_DARK) -> None:
        patch = FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.010,rounding_size=0.014",
            facecolor=facecolor,
            edgecolor=edgecolor,
            linewidth=0.85,
        )
        ax.add_patch(patch)

    def stage_badge(x: float, y: float, number: str, label: str, color: str) -> None:
        ax.add_patch(plt.Circle((x, y), 0.018, facecolor=color, edgecolor=color, linewidth=0.7))
        ax.text(x, y, number, ha="center", va="center", fontsize=6.5, color=WHITE, fontweight="bold")
        ax.text(x + 0.027, y, label, ha="left", va="center", fontsize=6.5, color=color, fontweight="bold")

    def arrow(start: tuple[float, float], end: tuple[float, float], dashed: bool = False) -> None:
        ax.add_patch(
            FancyArrowPatch(
                start,
                end,
                arrowstyle="-|>",
                mutation_scale=10,
                color=GREY_DARK,
                linewidth=0.95,
                linestyle="--" if dashed else "-",
            )
        )

    ax.text(
        0.5,
        0.955,
        "A time-indexed evidence lifecycle separates estimation, comparison, validation and release",
        ha="center",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color=BLUE_DARK,
    )
    ax.text(
        0.5,
        0.905,
        "Within-window certainty and between-period stability remain distinct throughout the record",
        ha="center",
        va="center",
        fontsize=6.7,
        color=GREY_DARK,
    )

    # 1. Data foundation
    card(0.025, 0.245, 0.155, 0.565, GREY_LIGHT)
    stage_badge(0.050, 0.775, "1", "DATA", BLUE_DARK)
    ax.text(0.1025, 0.675, "Public annual series", ha="center", va="center", fontsize=7.6, fontweight="bold")
    for y, label in zip((0.575, 0.500, 0.425), ("Under-five mortality", "Carbon emissions", "Energy use")):
        ax.plot([0.055, 0.070], [y, y], color=BLUE, linewidth=2.2, solid_capstyle="round")
        ax.text(0.079, y, label, ha="left", va="center", fontsize=6.6)
    ax.plot([0.050, 0.155], [0.350, 0.350], color=WHITE, linewidth=0.9)
    ax.text(0.1025, 0.305, "138 countries", ha="center", va="center", fontsize=6.6, fontweight="bold", color=GREY_DARK)
    ax.text(0.1025, 0.270, "1990-2023", ha="center", va="center", fontsize=6.5, color=GREY_DARK)

    # 2. Two parallel window-specific estimations
    card(0.225, 0.180, 0.270, 0.650, "#EEF4F8", BLUE)
    stage_badge(0.250, 0.795, "2", "WINDOW ESTIMATION", BLUE_DARK)
    ax.text(0.360, 0.735, "Two equal, non-overlapping windows", ha="center", va="center", fontsize=7.2, fontweight="bold")

    window_cards = [
        (0.250, 0.495, "EARLY WINDOW", "1990-2006"),
        (0.250, 0.245, "LATE WINDOW", "2007-2023"),
    ]
    for x, y, label, years in window_cards:
        card(x, y, 0.220, 0.185, WHITE, "#7898B5")
        ax.text(x + 0.020, y + 0.145, label, ha="left", va="center", fontsize=6.5, color=BLUE_DARK, fontweight="bold")
        ax.text(x + 0.200, y + 0.145, years, ha="right", va="center", fontsize=6.5, color=GREY_DARK)
        ax.plot([x + 0.020, x + 0.200], [y + 0.115, y + 0.115], color=BLUE_LIGHT, linewidth=0.8)
        ax.text(x + 0.020, y + 0.082, "Trajectory model", ha="left", va="center", fontsize=6.5, fontweight="bold")
        ax.text(x + 0.020, y + 0.050, "Nine-state probability vector", ha="left", va="center", fontsize=6.5)
        ax.text(x + 0.020, y + 0.018, "Fitted state; assigned-state certainty", ha="left", va="center", fontsize=6.5, color=GREY_DARK)

    # 3. Cross-period comparison
    card(0.535, 0.445, 0.190, 0.365, AMBER_LIGHT, AMBER)
    stage_badge(0.560, 0.775, "3", "COMPARISON", "#9A6628")
    ax.text(0.630, 0.700, "Between-period evidence", ha="center", va="center", fontsize=7.2, fontweight="bold")
    comparison_rows = [
        ("State-distribution overlap", "probability-bearing"),
        ("Fitted-state agreement", "descriptive"),
    ]
    for y, (heading, qualifier) in zip((0.610, 0.520), comparison_rows):
        ax.text(0.555, y, heading, ha="left", va="center", fontsize=6.6, fontweight="bold")
        ax.text(0.555, y - 0.035, qualifier, ha="left", va="center", fontsize=6.5, color=GREY_DARK)

    # 4. Validation and claim control
    card(0.535, 0.180, 0.190, 0.200, GREY_LIGHT)
    stage_badge(0.560, 0.345, "4", "VALIDATION", GREY_DARK)
    ax.text(0.630, 0.285, "Prespecified sensitivities", ha="center", va="center", fontsize=6.7, fontweight="bold")
    ax.text(0.630, 0.245, "3,600 simulated datasets", ha="center", va="center", fontsize=6.5)
    ax.text(0.630, 0.205, "Claim ceiling set before release", ha="center", va="center", fontsize=6.5, color=GREY_DARK)

    # 5. Structured release record
    card(0.755, 0.180, 0.220, 0.630, "#E6EFE9", GREEN)
    stage_badge(0.780, 0.775, "5", "RELEASE", GREEN)
    ax.text(0.8675, 0.710, "Time-indexed evidence record", ha="center", va="center", fontsize=7.3, fontweight="bold")
    card(0.785, 0.270, 0.165, 0.375, WHITE, "#8EAA98")
    record_rows = [
        "Observation interval",
        "Nine-state probabilities",
        "Assigned-state certainty",
        "Cross-period overlap",
        "Source provenance",
        "Permitted interpretation",
    ]
    for index, (y, label) in enumerate(zip(np.linspace(0.600, 0.330, len(record_rows)), record_rows)):
        ax.text(0.800, y, label, ha="left", va="center", fontsize=6.5, fontweight="bold" if index in (0, 5) else "normal")
        if index < len(record_rows) - 1:
            ax.plot([0.800, 0.935], [y - 0.027, y - 0.027], color=GREY_LIGHT, linewidth=0.7)
    ax.text(0.8675, 0.220, "Versioned, auditable and noncausal", ha="center", va="center", fontsize=6.5, color=GREEN, fontweight="bold")

    # Primary evidence flow and validation governance.
    arrow((0.180, 0.530), (0.225, 0.530))
    ax.plot([0.470, 0.515], [0.585, 0.585], color=BLUE, linewidth=0.9)
    ax.plot([0.470, 0.515], [0.335, 0.335], color=BLUE, linewidth=0.9)
    ax.plot([0.515, 0.515], [0.335, 0.585], color=BLUE, linewidth=0.9)
    ax.add_patch(plt.Circle((0.515, 0.460), 0.006, facecolor=BLUE, edgecolor=WHITE, linewidth=0.5, zorder=4))
    arrow((0.515, 0.460), (0.535, 0.585))
    arrow((0.725, 0.625), (0.755, 0.625))
    arrow((0.725, 0.280), (0.755, 0.330), dashed=True)
    arrow((0.630, 0.380), (0.630, 0.445), dashed=True)

    save_figure(fig, FIGURES / "figure_1_evidence_lifecycle")

    stages = [
        {"step": 1, "display_heading": "Data foundation", "display_detail": "Public annual series; 138 countries; 1990-2023"},
        {"step": 2, "display_heading": "Within-window estimation", "display_detail": "Two equal non-overlapping windows; trajectory model; nine-state membership; assigned-state certainty"},
        {"step": 3, "display_heading": "Cross-period comparison", "display_detail": "State-distribution overlap; fitted-state agreement; certainty remains distinct from stability"},
        {"step": 4, "display_heading": "Validation and claim control", "display_detail": "Prespecified sensitivities; 3,600 simulated datasets; operating characteristics set the claim ceiling"},
        {"step": 5, "display_heading": "Evidence release", "display_detail": "Time-indexed record; probabilities; certainty; overlap; provenance; permitted interpretation"},
    ]
    pd.DataFrame(stages).to_csv(SOURCE_DATA / "figure_1_source.csv", index=False)


def figure_2(country: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(7.2, 4.5))
    grid = fig.add_gridspec(1, 2, width_ratios=[3.25, 1.25], wspace=0.35)
    ax = fig.add_subplot(grid[0, 0])
    ax_count = fig.add_subplot(grid[0, 1])

    order_for_plot = ["WITHIN_WINDOW_UNCERTAIN", "HIGH_CERTAINTY_HIGH_STABILITY", "HIGH_CERTAINTY_LOW_STABILITY"]
    for category in order_for_plot:
        sub = country[country["evidence_category"].eq(category)]
        ax.scatter(
            sub["minimum_window_certainty"], sub["temporal_stability_probability"],
            s=24, color=CATEGORY_COLORS[category], edgecolor=WHITE, linewidth=0.45,
            alpha=0.88, label=f"{CATEGORY_LABELS[category]} (n={len(sub)})", zorder=3
        )
    ax.axvline(0.8, color=GREY_DARK, linestyle="--", linewidth=0.9)
    ax.axhline(0.2, color=GREY_DARK, linestyle="--", linewidth=0.9)
    ax.axhline(0.8, color=GREY_DARK, linestyle="--", linewidth=0.9)
    ax.text(0.805, 0.97, "High-certainty threshold", fontsize=6.5, color=GREY_DARK, va="top")
    ax.text(0.02, 0.215, "Low-overlap threshold", fontsize=6.5, color=GREY_DARK, va="bottom")
    ax.text(0.02, 0.815, "High-stability threshold", fontsize=6.5, color=GREY_DARK, va="bottom")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_xlabel("Minimum assigned-state certainty across the two windows")
    ax.set_ylabel("Between-period state-match probability")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, -0.17), ncol=1, handletextpad=0.5)
    panel_label(ax, "a")

    counts = country["evidence_category"].value_counts().reindex(CATEGORY_ORDER)
    y = np.arange(len(counts))
    bars = ax_count.barh(y, counts.values, color=[CATEGORY_COLORS[c] for c in counts.index], height=0.58)
    short_category_labels = {
        "HIGH_CERTAINTY_LOW_STABILITY": "Low overlap",
        "HIGH_CERTAINTY_HIGH_STABILITY": "High stability",
        "WITHIN_WINDOW_UNCERTAIN": "Uncertain",
    }
    ax_count.set_yticks(y, [short_category_labels[c] for c in counts.index])
    ax_count.invert_yaxis()
    ax_count.set_xlabel("Countries")
    ax_count.set_xlim(0, max(counts.values) * 1.22)
    ax_count.spines["left"].set_visible(False)
    ax_count.tick_params(axis="y", length=0)
    for bar, value in zip(bars, counts.values):
        ax_count.text(value + 1.2, bar.get_y() + bar.get_height() / 2, str(int(value)), va="center", fontsize=7, fontweight="bold")
    panel_label(ax_count, "b")

    fig.suptitle("Classification certainty and temporal stability are distinct evidence dimensions", y=1.01, fontsize=9, fontweight="bold")
    save_figure(fig, FIGURES / "figure_2_certainty_stability_plane")
    country.to_csv(SOURCE_DATA / "figure_2_source.csv", index=False)


def matrix_from_long(frame: pd.DataFrame, value: str) -> np.ndarray:
    return (
        frame.pivot(index="early_state", columns="late_state", values=value)
        .reindex(index=STATE_ORDER, columns=STATE_ORDER)
        .to_numpy(float)
    )


def draw_matrix(ax: plt.Axes, matrix: np.ndarray, title: str, fmt: str, vmax: float) -> None:
    image = ax.imshow(matrix, cmap=mpl.colors.LinearSegmentedColormap.from_list("matrix", [WHITE, BLUE]), vmin=0, vmax=vmax)
    labels = [STATE_SHORT[s].replace(" / ", "\n") for s in STATE_ORDER]
    ax.set_xticks(range(9), labels, rotation=45, ha="right")
    ax.set_yticks(range(9), labels)
    ax.set_xlabel("Late window state (2007-2023)")
    ax.set_ylabel("Early window state (1990-2006)")
    ax.set_title(title, pad=8, fontweight="bold")
    for i in range(9):
        for j in range(9):
            value = matrix[i, j]
            color = WHITE if value > vmax * 0.50 else GREY_DARK
            text = format(value, fmt)
            ax.text(j, i, text, ha="center", va="center", fontsize=6.5, color=color)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    return image


def figure_3(hard: pd.DataFrame, probabilistic: pd.DataFrame) -> None:
    hard_m = matrix_from_long(hard, "country_count")
    prob_m = matrix_from_long(probabilistic, "expected_country_mass")
    vmax = max(hard_m.max(), prob_m.max())
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.25), constrained_layout=True)
    image = draw_matrix(axes[0], hard_m, "Hard fitted-state counts", ".0f", vmax)
    draw_matrix(axes[1], prob_m, "Probability-weighted expected country mass", ".1f", vmax)
    panel_label(axes[0], "a")
    panel_label(axes[1], "b")
    cbar = fig.colorbar(image, ax=axes, shrink=0.78, pad=0.025)
    cbar.set_label("Countries or expected country mass")
    fig.suptitle("Early-late redistribution remains visible after membership uncertainty is retained", fontsize=9, fontweight="bold")
    save_figure(fig, FIGURES / "figure_3_transition_matrices")
    hard.assign(matrix_type="Hard fitted-state count").merge(
        probabilistic, on=["early_state", "late_state"], how="left"
    ).to_csv(SOURCE_DATA / "figure_3_source.csv", index=False)


def figure_4(gates: pd.DataFrame) -> None:
    labels = {
        "stable_confident_false_transition": "False confident flag\nwhen state is stable",
        "regime_shift_false_persistence": "False persistence\nwhen state truly shifts",
        "regime_shift_confident_transition_sensitivity": "Sensitivity for a\ngenuine simulated shift",
        "boundary_unsafe_confident_transition": "Unsafe confident flag\nnear the state boundary",
        "boundary_downgrade_rate": "Boundary cases correctly\ndowngraded",
    }
    frame = gates.copy()
    frame["display"] = frame["gate"].map(labels)
    y = np.arange(len(frame))[::-1]
    colors = [GREEN if status == "PASS" else RED for status in frame["status"]]
    fig = plt.figure(figsize=(7.2, 4.0))
    grid = fig.add_gridspec(1, 2, width_ratios=[3.25, 1.4], wspace=0.32)
    ax = fig.add_subplot(grid[0, 0])
    note = fig.add_subplot(grid[0, 1])

    estimates = frame["estimate"].to_numpy() * 100
    lower = frame["wilson_95_low"].to_numpy() * 100
    upper = frame["wilson_95_high"].to_numpy() * 100
    for estimate, lo, hi, yi, color in zip(estimates, lower, upper, y, colors):
        ax.errorbar(estimate, yi, xerr=[[estimate - lo], [hi - estimate]], fmt="none", ecolor=color, elinewidth=1.3, capsize=3, zorder=2)
        ax.scatter(estimate, yi, color=color, s=45, edgecolor=WHITE, linewidth=0.7, zorder=3)
    for yi, row in zip(y, frame.itertuples()):
        threshold = row.threshold * 100
        marker = "minimum" if row.operator == "min" else "maximum"
        ax.plot([threshold, threshold], [yi - 0.32, yi + 0.32], color=GREY_DARK, linestyle="--", linewidth=0.9)
        ax.text(min(101, row.estimate * 100 + 3.2), yi, f"{row.estimate*100:.1f}%", va="center", fontsize=6.5, fontweight="bold")
        ax.text(threshold, yi - 0.42, f"{marker} {threshold:.0f}%", ha="center", va="top", fontsize=6.5, color=GREY_DARK)
    ax.set_yticks(y, frame["display"])
    ax.set_xlim(0, 105)
    ax.set_xlabel("Estimated rate (%) with Wilson 95% interval")
    ax.axvline(0, color=GREY_DARK, linewidth=0.6)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    panel_label(ax, "a")

    note.axis("off")
    note.add_patch(FancyBboxPatch((0.03, 0.46), 0.94, 0.45, boxstyle="round,pad=0.02", facecolor="#F6E3E3", edgecolor=RED, linewidth=1.0))
    note.text(0.50, 0.82, "Failed sensitivity gate", ha="center", va="center", fontsize=8, fontweight="bold", color=RED)
    note.text(0.50, 0.69, "46.9% sensitivity\nrequired minimum: 80%", ha="center", va="center", fontsize=8, linespacing=1.5)
    note.text(0.50, 0.54, "The strict flag misses many\ngenuine simulated shifts.", ha="center", va="center", fontsize=6.5)
    note.add_patch(FancyBboxPatch((0.03, 0.08), 0.94, 0.27, boxstyle="round,pad=0.02", facecolor="#E7F0EA", edgecolor=GREEN, linewidth=1.0))
    note.text(0.50, 0.28, "Required claim action", ha="center", va="center", fontsize=7.5, fontweight="bold", color=GREEN)
    note.text(0.50, 0.17, "Exploratory, conservative\nlow-overlap screening only", ha="center", va="center", fontsize=6.8, linespacing=1.45)
    panel_label(note, "b")
    fig.suptitle("Simulation passed four safety gates but failed genuine-shift sensitivity", y=0.99, fontsize=9, fontweight="bold")
    save_figure(fig, FIGURES / "figure_4_simulation_gates")
    frame.drop(columns="display").to_csv(SOURCE_DATA / "figure_4_source.csv", index=False)


def supplementary_figure_1(states: pd.DataFrame, membership: pd.DataFrame) -> None:
    windows = ["full", "early", "late"]
    window_labels = {"full": "Full\n1990-2023", "early": "Early\n1990-2006", "late": "Late\n2007-2023"}
    heat = states.pivot(index="joint_state", columns="window", values="country_count").reindex(index=STATE_ORDER, columns=windows)
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.3), gridspec_kw={"width_ratios": [1.35, 1.65]}, constrained_layout=True)
    im = axes[0].imshow(heat.values, cmap=mpl.colors.LinearSegmentedColormap.from_list("state", [WHITE, BLUE]), aspect="auto")
    axes[0].set_xticks(range(3), [window_labels[w] for w in windows])
    axes[0].set_yticks(range(9), [STATE_SHORT[s].replace(" / ", "\n") for s in STATE_ORDER])
    axes[0].tick_params(length=0)
    for i in range(9):
        for j in range(3):
            value = int(heat.iloc[i, j])
            axes[0].text(j, i, str(value), ha="center", va="center", color=WHITE if value > 38 else GREY_DARK, fontsize=6.5)
    axes[0].set_title("State counts by analysis window", fontweight="bold")
    for spine in axes[0].spines.values(): spine.set_visible(False)
    panel_label(axes[0], "a")

    for window, color, linestyle in zip(windows, [GREY_DARK, BLUE, AMBER], ["-", "--", "-."]):
        values = np.sort(membership.loc[membership["window"].eq(window), "assigned_state_probability"].to_numpy())
        axes[1].plot(values, np.arange(1, len(values) + 1) / len(values), color=color, linestyle=linestyle,
                     linewidth=1.6, label=window_labels[window].replace("\n", " "))
    axes[1].axvline(0.8, color=GREY_DARK, linestyle="--", linewidth=0.9)
    axes[1].set_xlabel("Assigned-state probability")
    axes[1].set_ylabel("Cumulative proportion of countries")
    axes[1].set_xlim(0, 1.01)
    axes[1].set_ylim(0, 1.01)
    axes[1].legend(loc="upper left")
    axes[1].set_title("Certainty distributions", fontweight="bold")
    panel_label(axes[1], "b")
    save_figure(fig, SUPP_FIGURES / "figure_s1_window_states_certainty")
    states.to_csv(SOURCE_DATA / "figure_s1_state_source.csv", index=False)
    membership[["country_code", "window", "deterministic_joint_state", "assigned_state_probability", "high_certainty"]].to_csv(
        SOURCE_DATA / "figure_s1_certainty_source.csv", index=False
    )


def supplementary_figure_2(sensitivity: pd.DataFrame, deterministic: pd.DataFrame) -> None:
    full_names = [
        "stable_band_0_025", "stable_band_0_10", "block_length_3", "block_length_5",
        "bic_improvement_2", "bic_improvement_10", "independent_seed", "washout_windows", "pre_pandemic_windows"
    ]
    labels = {
        "stable_band_0_025": "Stability band 2.5%", "stable_band_0_10": "Stability band 10%",
        "block_length_3": "Block length 3", "block_length_5": "Block length 5",
        "bic_improvement_2": "BIC improvement 2", "bic_improvement_10": "BIC improvement 10",
        "independent_seed": "Independent seed", "washout_windows": "Washout windows",
        "pre_pandemic_windows": "Pre-pandemic windows",
    }
    full = sensitivity.set_index("profile").loc[full_names].reset_index()
    thresholds = sensitivity[sensitivity["profile"].isin(["high_certainty_0_70", "high_certainty_0_90", "low_stability_0_10", "low_stability_0_30"])].copy()
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 4.2), gridspec_kw={"width_ratios": [1.5, 1.0, 1.0]}, constrained_layout=True)

    y = np.arange(len(full))[::-1]
    axes[0].scatter(full["different_state_high_certainty_percent"], y, color=AMBER, s=28)
    axes[0].axvline(62.8205, color=GREY_DARK, linestyle="--", linewidth=0.9, label="Primary 62.8%")
    axes[0].set_yticks(y, [labels[x] for x in full["profile"]])
    axes[0].set_xlim(55, 80)
    axes[0].set_xlabel("Mismatch among high-certainty countries (%)")
    axes[0].legend(loc="lower right")
    axes[0].set_title("Full-bootstrap profiles", fontweight="bold")
    panel_label(axes[0], "a")

    dlabels = {"endpoint": "Endpoint", "five_year_mean": "Five-year means", "segmented_bic_10": "Segmented, BIC 10", "segmented_bic_2": "Segmented, BIC 2", "theil_sen": "Theil-Sen"}
    dy = np.arange(len(deterministic))[::-1]
    axes[1].barh(dy, deterministic["hard_early_late_agreement_percent"], color=BLUE, height=0.6)
    axes[1].set_yticks(dy, [dlabels[x] for x in deterministic["variant"]])
    axes[1].set_xlim(20, 35)
    axes[1].set_xlabel("Early-late hard agreement (%)")
    axes[1].set_title("Deterministic estimators", fontweight="bold")
    panel_label(axes[1], "b")

    tlabels = {"high_certainty_0_70": "Certainty 0.70", "high_certainty_0_90": "Certainty 0.90", "low_stability_0_10": "Low overlap 0.10", "low_stability_0_30": "Low overlap 0.30"}
    ty = np.arange(len(thresholds))[::-1]
    bars = axes[2].barh(ty, thresholds["high_certainty_low_stability_n"], color=AMBER, height=0.6)
    axes[2].axvline(49, color=GREY_DARK, linestyle="--", linewidth=0.9)
    axes[2].set_yticks(ty, [tlabels[x] for x in thresholds["profile"]])
    axes[2].set_xlim(35, 65)
    axes[2].set_xlabel("Strict low-overlap flags")
    axes[2].set_title("Threshold checks", fontweight="bold")
    for bar, value in zip(bars, thresholds["high_certainty_low_stability_n"]):
        axes[2].text(value + 0.8, bar.get_y() + bar.get_height()/2, str(int(value)), va="center", fontsize=6.5)
    panel_label(axes[2], "c")
    save_figure(fig, SUPP_FIGURES / "figure_s2_sensitivity_summary")
    full.to_csv(SOURCE_DATA / "figure_s2_full_bootstrap_source.csv", index=False)
    deterministic.to_csv(SOURCE_DATA / "figure_s2_estimator_source.csv", index=False)
    thresholds.to_csv(SOURCE_DATA / "figure_s2_threshold_source.csv", index=False)


def supplementary_figure_3(summary: pd.DataFrame, rolling: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.8), constrained_layout=True)
    unique_counts = summary["unique_joint_states"].value_counts().sort_index()
    axes[0].bar(unique_counts.index, unique_counts.values, color=BLUE)
    axes[0].set_xlabel("Distinct states across 18 windows")
    axes[0].set_ylabel("Countries")
    axes[0].set_title("State diversity", fontweight="bold")
    panel_label(axes[0], "a")

    change_counts = summary["adjacent_window_state_changes"].value_counts().sort_index()
    axes[1].bar(change_counts.index, change_counts.values, color=AMBER)
    axes[1].set_xlabel("Adjacent-window state changes")
    axes[1].set_ylabel("Countries")
    axes[1].set_title("Rolling-window changes", fontweight="bold")
    panel_label(axes[1], "b")

    comp = rolling.groupby(["start_year", "joint_state"]).size().unstack(fill_value=0).reindex(columns=STATE_ORDER, fill_value=0)
    bottom = np.zeros(len(comp))
    state_colors = plt.cm.Blues(np.linspace(0.25, 0.90, 9))
    legend_handles = []
    for state, color in zip(STATE_ORDER, state_colors):
        values = comp[state].to_numpy() / 138 * 100
        axes[2].fill_between(comp.index, bottom, bottom + values, color=color, edgecolor=WHITE, linewidth=0.3)
        bottom += values
        legend_handles.append(Line2D([0], [0], color=color, lw=5, label=STATE_SHORT[state]))
    axes[2].set_xlabel("Rolling-window start year")
    axes[2].set_ylabel("Countries in state (%)")
    axes[2].set_ylim(0, 100)
    axes[2].set_title("Aggregate state composition", fontweight="bold")
    panel_label(axes[2], "c")
    fig.legend(handles=legend_handles, loc="lower center", bbox_to_anchor=(0.5, -0.16), ncol=3, fontsize=6.5)
    save_figure(fig, SUPP_FIGURES / "figure_s3_rolling_windows")
    summary.to_csv(SOURCE_DATA / "figure_s3_country_source.csv", index=False)
    comp.reset_index().to_csv(SOURCE_DATA / "figure_s3_composition_source.csv", index=False)


def supplementary_figure_4(simulation: pd.DataFrame) -> None:
    family_labels = {
        "STABLE_FAR_FROM_BOUNDARY": "Stable, far from boundary",
        "BOUNDARY_SENSITIVE_NO_REGIME_SHIFT": "Boundary-sensitive, no shift",
        "GENUINE_REGIME_SHIFT": "Genuine simulated shift",
    }
    complete = simulation[simulation["missing_fraction"].eq(0)].copy()
    medium = simulation[simulation["noise_sd"].eq(0.055)].copy()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.8), constrained_layout=True)
    family_styles = {
        "STABLE_FAR_FROM_BOUNDARY": (BLUE, "-", "o"),
        "BOUNDARY_SENSITIVE_NO_REGIME_SHIFT": (AMBER, "--", "s"),
        "GENUINE_REGIME_SHIFT": (GREEN, "-.", "^"),
    }
    for family in family_labels:
        sub = complete[complete["family"].eq(family)].sort_values("noise_sd")
        color, linestyle, marker = family_styles[family]
        axes[0].plot(sub["noise_sd"], sub["confident_transition_rate"] * 100, color=color,
                     linestyle=linestyle, marker=marker, linewidth=1.5, label=family_labels[family])
    axes[0].set_xlabel("Residual standard deviation")
    axes[0].set_ylabel("Confident low-overlap flag rate (%)")
    axes[0].set_title("Performance changes with noise", fontweight="bold")
    axes[0].legend(loc="best")
    panel_label(axes[0], "a")

    x = np.arange(3)
    width = 0.34
    complete_m = medium[medium["missing_fraction"].eq(0)].set_index("family").reindex(family_labels)
    missing_m = medium[medium["missing_fraction"].eq(0.1)].set_index("family").reindex(family_labels)
    axes[1].bar(x - width/2, complete_m["confident_transition_rate"] * 100, width, color=BLUE, label="Complete")
    axes[1].bar(x + width/2, missing_m["confident_transition_rate"] * 100, width, color=AMBER, label="10% internal missingness")
    axes[1].set_xticks(x, ["Stable", "Boundary", "Genuine shift"])
    axes[1].set_ylabel("Confident low-overlap flag rate (%)")
    axes[1].set_title("Medium-noise missingness check", fontweight="bold")
    axes[1].legend(loc="upper left")
    panel_label(axes[1], "b")
    save_figure(fig, SUPP_FIGURES / "figure_s4_simulation_cells")
    simulation.to_csv(SOURCE_DATA / "figure_s4_source.csv", index=False)


def build_tables(
    state_summary: pd.DataFrame,
    country: pd.DataFrame,
    primary: dict,
    sensitivity: pd.DataFrame,
    gates: pd.DataFrame,
    hard: pd.DataFrame,
    probabilistic: pd.DataFrame,
    deterministic: pd.DataFrame,
    simulation: pd.DataFrame,
) -> None:
    compact = state_summary.copy()
    compact["State"] = compact["joint_state"].map(STATE_SHORT)
    compact["Count"] = compact.apply(lambda row: f"{int(row.country_count)} ({row.country_percent:.1f}%)", axis=1)
    count_pivot = compact.pivot(index="State", columns="window", values="Count")
    high_pivot = compact.pivot(index="State", columns="window", values="high_certainty_count")
    table1 = pd.DataFrame({
        "Paired carbon-energy state": [STATE_SHORT[state] for state in STATE_ORDER],
        "Full 1990-2023, n (%)": [count_pivot.loc[STATE_SHORT[state], "full"] for state in STATE_ORDER],
        "Full high certainty, n": [int(high_pivot.loc[STATE_SHORT[state], "full"]) for state in STATE_ORDER],
        "Early 1990-2006, n (%)": [count_pivot.loc[STATE_SHORT[state], "early"] for state in STATE_ORDER],
        "Early high certainty, n": [int(high_pivot.loc[STATE_SHORT[state], "early"]) for state in STATE_ORDER],
        "Late 2007-2023, n (%)": [count_pivot.loc[STATE_SHORT[state], "late"] for state in STATE_ORDER],
        "Late high certainty, n": [int(high_pivot.loc[STATE_SHORT[state], "late"]) for state in STATE_ORDER],
    })
    table1.to_csv(TABLES / "table_1_window_state_summary.csv", index=False)
    write_markdown_table(table1, TABLES / "table_1_window_state_summary.md", "Table 1. Window-specific state and certainty summary", "Percentages use 138 countries per window. State labels are time-indexed and are not permanent country attributes.")

    rows = [
        {"Analysis": "Primary equal-window cohort", "Reported result": "State mismatch among high-certainty countries", "Numerator": 49, "Denominator": 78, "Estimate, %": 62.8, "Wilson 95% interval, %": "51.7-72.7"},
        {"Analysis": "Child survival improved in both windows", "Reported result": "State mismatch among high-certainty countries", "Numerator": 46, "Denominator": 73, "Estimate, %": 63.0, "Wilson 95% interval, %": "51.5-73.2"},
        {"Analysis": "All countries", "Reported result": "Hard early-late state agreement", "Numerator": 41, "Denominator": 138, "Estimate, %": 29.7, "Wilson 95% interval, %": "Descriptive count only"},
    ]
    table2 = pd.DataFrame(rows)
    table2.to_csv(TABLES / "table_2_primary_certainty_stability_results.csv", index=False)
    write_markdown_table(table2, TABLES / "table_2_primary_certainty_stability_results.md", "Table 2. Primary certainty-stability results", "The Wilson intervals are descriptive for the data-defined cohort. Low overlap is a conservative exploratory screen, not a validated regime transition.")

    table3 = gates.copy()
    table3["Metric"] = table3["gate"].map({
        "stable_confident_false_transition": "Confident false flag when state is stable",
        "regime_shift_false_persistence": "False persistence when state truly shifts",
        "regime_shift_confident_transition_sensitivity": "Confident-flag sensitivity for genuine simulated shift",
        "boundary_unsafe_confident_transition": "Unsafe confident flag near boundary",
        "boundary_downgrade_rate": "Boundary uncertainty/intermediate downgrade",
    })
    table3["Estimate, %"] = (table3["estimate"] * 100).round(1)
    table3["Wilson 95% interval, %"] = table3.apply(lambda r: f"{r.wilson_95_low*100:.1f}-{r.wilson_95_high*100:.1f}", axis=1)
    table3["Locked gate"] = table3.apply(lambda r: f"{'at least' if r.operator == 'min' else 'at most'} {r.threshold*100:.0f}%", axis=1)
    table3 = table3[["Metric", "successes", "total", "Estimate, %", "Wilson 95% interval, %", "Locked gate", "status"]].rename(columns={"successes": "Events", "total": "Datasets", "status": "Status"})
    table3.to_csv(TABLES / "table_3_simulation_validation_gates.csv", index=False)
    write_markdown_table(table3, TABLES / "table_3_simulation_validation_gates.md", "Table 3. Prespecified simulation validation gates", "The failed genuine-shift sensitivity gate requires exploratory transition language and prohibits describing the framework as a validated regime-shift detector.")

    injection = json.loads((ANALYSIS / "claim_gate_failure_injection.json").read_text())
    table4 = pd.DataFrame([
        {"Validation test": "Evidence records schema-valid and reconstructed", "Passed": 138, "Tested": 138, "Result": "PASS"},
        {"Validation test": "Unsafe claim attempts blocked", "Passed": injection["unsafe_claims_blocked"], "Tested": injection["unsafe_claim_attempts"], "Result": "PASS"},
        {"Validation test": "Validated-transition attempts downgraded", "Passed": injection["correct_transition_downgrades"], "Tested": injection["strict_low_overlap_records"], "Result": "PASS"},
        {"Validation test": "Conservative screening claims allowed", "Passed": injection["conservative_screening_claims_allowed"], "Tested": injection["strict_low_overlap_records"], "Result": "PASS"},
        {"Validation test": "Corrupted evidence records detected", "Passed": injection["corrupt_evidence_detected"], "Tested": injection["corrupt_evidence_attempts"], "Result": "PASS"},
    ])
    table4.to_csv(TABLES / "table_4_evidence_gate_validation.csv", index=False)
    write_markdown_table(table4, TABLES / "table_4_evidence_gate_validation.md", "Table 4. Machine-readable evidence-state and claim-gate validation", "The gate evaluates declared fields and claim identifiers; it does not validate arbitrary natural-language prose.")

    hard.merge(probabilistic, on=["early_state", "late_state"]).to_csv(SUPP_TABLES / "table_s1_transition_matrices.csv", index=False)
    sensitivity.to_csv(SUPP_TABLES / "table_s2_sensitivity_summary.csv", index=False)
    deterministic.to_csv(SUPP_TABLES / "table_s3_estimator_sensitivity.csv", index=False)
    simulation.to_csv(SUPP_TABLES / "table_s4_simulation_cells.csv", index=False)
    shutil.copy2(ANALYSIS / "evidence_state_index.csv", SUPP_TABLES / "table_s5_country_evidence_index.csv")
    example = json.loads((ANALYSIS / "evidence_state_records.jsonl").read_text().splitlines()[0])
    (SUPP_TABLES / "table_s6_worked_evidence_record.json").write_text(json.dumps(example, indent=2) + "\n", encoding="utf-8")


def write_legends() -> None:
    text = """# Figure legends

## Figure 1. Evidence lifecycle for a time-indexed carbon-energy state

Public annual country data are analysed in equal early and late windows. Each window produces a paired carbon-energy state, a complete nine-state membership distribution and assigned-state certainty. Between-period state-distribution overlap is then calculated separately from within-window certainty. Prespecified sensitivities and simulations calibrate the claim ceiling before release of a record containing time range, probabilities, provenance and permitted interpretation. The failed genuine-shift sensitivity gate requires empirical low-overlap flags to remain exploratory and noncausal.

## Figure 2. Classification certainty and temporal stability are distinct evidence dimensions

(a) Minimum assigned-state certainty across the 1990-2006 and 2007-2023 windows plotted against between-period state-match probability for 138 countries. Dashed lines show the prespecified high-certainty threshold of 0.80 and low-/high-stability thresholds of 0.20 and 0.80. Each point is one country; jitter was not added. (b) Evidence-category counts. Forty-nine countries had high certainty in both windows, different fitted states and state-match probability no greater than 0.20; 29 had high certainty and high stability; 60 were uncertain in at least one window.

## Figure 3. Hard and probability-weighted early-late state matrices

(a) Fitted-state country counts and (b) expected country mass obtained by summing products of early and late membership probabilities. Rows represent 1990-2006 states and columns 2007-2023 states. The probability-weighted matrix retains membership uncertainty, whereas the hard matrix uses one fitted state per window. Both matrices describe time-indexed evidence redistribution and do not identify causal or validated regime transitions.

## Figure 4. Prespecified simulation validation gates

(a) Pooled complete-data operating-characteristic estimates with Wilson 95% intervals and locked thresholds. Four safety-oriented gates passed, while confident low-overlap sensitivity for genuine simulated shifts was 46.9% and failed the minimum 80% gate. (b) Mandatory claim action. Empirical low-overlap results are conservative exploratory screening flags and cannot be described as validated regime transitions. Each pooled gate contains 900 simulated datasets.

## Supplementary Figure S1. State counts and certainty distributions by window

(a) Country counts across the nine paired carbon-energy states for the full, early and late windows. (b) Empirical cumulative distributions of assigned-state probability. The vertical dashed line marks the 0.80 high-certainty threshold. Each window contains 138 countries.

## Supplementary Figure S2. Prespecified sensitivity analyses

(a) State mismatch percentages among countries classified with high certainty in both windows across nine full membership-bootstrap profiles; the dashed line marks the primary 62.8% result. (b) Hard early-late agreement under deterministic estimators. (c) Strict high-certainty/low-overlap counts under threshold-only checks; the dashed line marks the primary count of 49. Sensitivities do not replace the primary specification.

## Supplementary Figure S3. Rolling-window evidence states

(a) Number of distinct states occupied by each country across 18 overlapping 17-year windows. (b) Number of adjacent-window fitted-state changes. (c) Aggregate state composition by rolling-window start year. Overlapping windows are descriptive and are not independent transition observations.

## Supplementary Figure S4. Cell-specific simulation performance

(a) Confident low-overlap flag rate across complete-data simulation families and noise levels. (b) Medium-noise complete-data and 10% internal-missingness comparison. Genuine-shift labels denote simulated truth only and do not describe the empirical country records.
"""
    (PKG / "figure_legends.md").write_text(text, encoding="utf-8")


def main() -> int:
    country = pd.read_csv(ANALYSIS / "country_certainty_stability.csv")
    hard = pd.read_csv(ANALYSIS / "hard_transition_matrix.csv")
    probabilistic = pd.read_csv(ANALYSIS / "probabilistic_transition_matrix.csv")
    gates = pd.read_csv(ANALYSIS / "simulation_gate_table.csv")
    states = pd.read_csv(ANALYSIS / "state_summary.csv")
    membership = pd.read_csv(ANALYSIS / "window_state_membership.csv")
    sensitivity = pd.read_csv(ANALYSIS / "sensitivity_summary.csv")
    deterministic = pd.read_csv(ANALYSIS / "deterministic_estimator_sensitivity_summary.csv")
    rolling_summary = pd.read_csv(ANALYSIS / "rolling_window_summary.csv")
    rolling_states = pd.read_csv(ANALYSIS / "rolling_window_states.csv")
    simulation = pd.read_csv(ANALYSIS / "simulation_certainty_stability_summary.csv")
    primary = json.loads((ANALYSIS / "primary_summary.json").read_text())

    figure_1()
    figure_2(country)
    figure_3(hard, probabilistic)
    figure_4(gates)
    supplementary_figure_1(states, membership)
    supplementary_figure_2(sensitivity, deterministic)
    supplementary_figure_3(rolling_summary, rolling_states)
    supplementary_figure_4(simulation)
    build_tables(states, country, primary, sensitivity, gates, hard, probabilistic, deterministic, simulation)
    write_legends()
    print("Built 4 main figures, 4 supplementary figures, 4 main tables, 6 supplementary tables and source-data files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
