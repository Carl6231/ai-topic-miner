#!/usr/bin/env python3
"""Build the five-main-figure plus Extended Data DHS visual system.

The script uses only locked, disclosure-safe summaries that already support the
manuscript. It adds no regression, inferential test, causal estimand, or country
score. All drawing, previewing, and export are Python/matplotlib/Pillow only.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle
from PIL import Image

import build_dhs_publication_figures_v2 as base


ROOT = Path(__file__).resolve().parents[1]
PRE = ROOT / "reports/dhs_cross_scale/preflight"
LOCK = ROOT / "reports/dhs_cross_scale/analytic_lock"
RESULTS = ROOT / "reports/dhs_cross_scale/results"
CROSS = ROOT / "reports/dhs_cross_scale/cross_scale"
OUTPUT = ROOT / "reports/dhs_cross_scale/publication_v3"
FIGURES = OUTPUT / "figures"
SOURCE = OUTPUT / "source_data"

INK = base.INK
MUTED = base.MUTED
GRID = base.GRID
ROW_BAND = base.ROW_BAND
BLUE = base.BLUE
BLUE_LIGHT = base.BLUE_LIGHT
TEAL = base.TEAL
TEAL_LIGHT = base.TEAL_LIGHT
ORANGE = base.ORANGE
ORANGE_LIGHT = base.ORANGE_LIGHT
PURPLE = base.PURPLE
PURPLE_LIGHT = base.PURPLE_LIGHT
GREY = base.GREY
GREY_LIGHT = base.GREY_LIGHT

COUNTRY_COLORS = base.COUNTRY_COLORS
COUNTRY_MARKERS = base.COUNTRY_MARKERS
COUNTRY_STYLES = base.COUNTRY_STYLES
COUNTRY_NAMES = base.COUNTRY_NAMES

CODE_TO_ISO3 = {"KE": "KEN", "LB": "LBR", "NI": "NER", "NP": "NPL", "ZM": "ZMB"}
CODE_TO_NAME = {"KE": "Kenya", "LB": "Liberia", "NI": "Niger", "NP": "Nepal", "ZM": "Zambia"}
ISO3_ORDER = ["KEN", "LBR", "NER", "NPL", "ZMB"]

STATE_COLORS = {
    "adequate": GREY,
    "wash_only": BLUE,
    "energy_only": ORANGE,
    "double_gap": TEAL,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def configure_style() -> None:
    base.configure_style()
    mpl.rcParams.update(
        {
            "font.size": 6.8,
            "axes.labelsize": 7.0,
            "axes.titlesize": 8.0,
            "xtick.labelsize": 6.5,
            "ytick.labelsize": 6.5,
            "legend.fontsize": 6.5,
        }
    )


def panel_label(ax: plt.Axes, label: str, x: float = -0.10, y: float = 1.04) -> None:
    base.panel_label(ax, label, x=x, y=y)


def export_v3(fig: plt.Figure, stem: str) -> list[Path]:
    outputs = base.export(fig, stem)
    png = FIGURES / f"{stem}.png"
    reduced = FIGURES / f"{stem}_reduced_preview.png"
    with Image.open(png) as image:
        preview = image.convert("RGB")
        preview.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        preview.save(reduced, dpi=(300, 300))
    outputs.append(reduced)
    plt.close(fig)
    return outputs


def save_source(frame: pd.DataFrame, name: str) -> Path:
    path = SOURCE / name
    frame.to_csv(path, index=False)
    return path


def clean_axis(ax: plt.Axes, *, grid: bool = False) -> None:
    if grid:
        ax.grid(axis="both", color=GRID, linewidth=0.42, alpha=0.82)
        ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def survey_label(country_code: str, survey_year: int | float) -> str:
    return f"{CODE_TO_NAME[country_code]} {int(survey_year)}"


def country_handles() -> list[Line2D]:
    return [
        Line2D(
            [0],
            [0],
            color=COUNTRY_COLORS[iso3],
            marker=COUNTRY_MARKERS[iso3],
            linestyle=COUNTRY_STYLES[iso3],
            linewidth=1.0,
            markersize=3.5,
            label=COUNTRY_NAMES[iso3],
        )
        for iso3 in ISO3_ORDER
    ]


def state_handles() -> list[Patch]:
    return [
        Patch(facecolor=GREY_LIGHT, edgecolor=GREY, label="Adequate in both"),
        Patch(facecolor=BLUE_LIGHT, edgecolor=BLUE, label="WASH-only gap"),
        Patch(facecolor=ORANGE_LIGHT, edgecolor=ORANGE, label="Energy-only gap"),
        Patch(facecolor=TEAL_LIGHT, edgecolor=TEAL, label="Double gap"),
    ]


def build_figure_1(
    preflight: pd.DataFrame,
    matched: pd.DataFrame,
) -> list[Path]:
    """Six formal panels, thirteen atomic views."""
    fig = plt.figure(figsize=(7.2, 7.25))
    outer = fig.add_gridspec(
        3,
        2,
        height_ratios=[1.0, 1.05, 1.02],
        width_ratios=[1.02, 0.98],
        hspace=0.29,
        wspace=0.24,
    )
    ax_a = fig.add_subplot(outer[0, 0])
    ax_b = fig.add_subplot(outer[0, 1])
    ax_c = fig.add_subplot(outer[1, 0])
    ax_d = fig.add_subplot(outer[1, 1])
    ax_e = fig.add_subplot(outer[2, 0])
    ax_f = fig.add_subplot(outer[2, 1])

    for ax in (ax_a, ax_c, ax_d, ax_e, ax_f):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

    # a — two data scales and one disclosure-safe link.
    panel_label(ax_a, "a", x=-0.02, y=1.01)
    ax_a.text(0.02, 0.97, "Data scales and disclosure-safe linkage", fontsize=8.0, fontweight="semibold", va="top")
    base.rounded_box(
        ax_a,
        0.03,
        0.58,
        0.42,
        0.24,
        facecolor=BLUE_LIGHT,
        edgecolor=BLUE,
        title="Household surveys",
        body="DHS children’s records\n16 surveys · 5 countries",
        title_color=BLUE,
    )
    base.rounded_box(
        ax_a,
        0.55,
        0.58,
        0.42,
        0.24,
        facecolor=TEAL_LIGHT,
        edgecolor=TEAL,
        title="National annual series",
        body="WHO GHE mortality\nWDI/JMP service access",
        title_color=TEAL,
    )
    base.arrow(ax_a, (0.24, 0.56), (0.39, 0.39))
    base.arrow(ax_a, (0.76, 0.56), (0.61, 0.39))
    base.rounded_box(
        ax_a,
        0.20,
        0.12,
        0.60,
        0.24,
        facecolor=GREY_LIGHT,
        edgecolor=GREY,
        title="Survey-year summary",
        body="Matched by country and year\nNo microdata or GPS export",
        title_color=INK,
    )

    # b — five timeline atomic views.
    panel_label(ax_b, "b")
    ax_b.set_title("Survey coverage by country and year", loc="left", pad=7)
    timeline = (
        matched[["country_iso3", "country_name", "survey_year", "survey_id"]]
        .sort_values(["country_iso3", "survey_year"])
        .copy()
    )
    y_map = {iso3: len(ISO3_ORDER) - 1 - index for index, iso3 in enumerate(ISO3_ORDER)}
    for row_idx, iso3 in enumerate(ISO3_ORDER):
        y = y_map[iso3]
        if row_idx % 2 == 1:
            ax_b.axhspan(y - 0.45, y + 0.45, color=ROW_BAND, zorder=0)
        country = timeline.loc[timeline["country_iso3"].eq(iso3)]
        ax_b.hlines(y, country["survey_year"].min(), country["survey_year"].max(), color=GRID, linewidth=1.0)
        ax_b.scatter(
            country["survey_year"],
            np.repeat(y, len(country)),
            color=COUNTRY_COLORS[iso3],
            marker=COUNTRY_MARKERS[iso3],
            s=25,
            zorder=3,
        )
        for year in country["survey_year"]:
            ax_b.text(year, y + 0.19, str(int(year)), ha="center", va="bottom", fontsize=6.5, color=COUNTRY_COLORS[iso3])
    ax_b.set_yticks([y_map[iso3] for iso3 in ISO3_ORDER], [COUNTRY_NAMES[iso3] for iso3 in ISO3_ORDER])
    ax_b.set_xlim(1999.5, 2020.5)
    ax_b.set_xticks([2000, 2005, 2010, 2015, 2020])
    ax_b.set_xlabel("Survey year")
    ax_b.tick_params(axis="y", length=0)
    clean_axis(ax_b, grid=False)

    # c — analysis flow.
    panel_label(ax_c, "c", x=-0.02, y=1.01)
    ax_c.text(0.02, 0.97, "Prespecified participant and survey gates", fontsize=8.0, fontweight="semibold", va="top")
    flow = [
        ("Descriptive inventory", "124,329 children · 16 surveys", BLUE_LIGHT, BLUE),
        ("Strict exposure ready", "113,291 children", PURPLE_LIGHT, PURPLE),
        ("Primary complete case", "109,456 children · 15 surveys", TEAL_LIGHT, TEAL),
    ]
    y_positions = [0.68, 0.39, 0.10]
    for (title, body, fill, edge), y in zip(flow, y_positions):
        base.rounded_box(
            ax_c,
            0.10,
            y,
            0.80,
            0.18,
            facecolor=fill,
            edgecolor=edge,
            title=title,
            body=body,
            title_color=edge,
        )
    base.arrow(ax_c, (0.50, 0.67), (0.50, 0.59))
    base.arrow(ax_c, (0.50, 0.38), (0.50, 0.30))

    # d — four component-definition atomic views.
    panel_label(ax_d, "d", x=-0.02, y=1.01)
    ax_d.text(0.02, 0.97, "Four measured service components", fontsize=8.0, fontweight="semibold", va="top")
    component_cards = [
        ("Drinking water", "Source proxy +\n≤30-min collection", BLUE_LIGHT, BLUE),
        ("Sanitation", "Improved proxy +\nnot shared", BLUE_LIGHT, BLUE),
        ("Cooking fuel", "Clean-fuel proxy", ORANGE_LIGHT, ORANGE),
        ("Electricity", "Access present", ORANGE_LIGHT, ORANGE),
    ]
    positions = [(0.04, 0.56), (0.52, 0.56), (0.04, 0.20), (0.52, 0.20)]
    for (title, body, fill, edge), (x, y) in zip(component_cards, positions):
        base.rounded_box(
            ax_d,
            x,
            y,
            0.43,
            0.25,
            facecolor=fill,
            edgecolor=edge,
            title=title,
            body=body,
            title_color=edge,
            title_size=6.8,
            body_size=5.8,
        )
    ax_d.text(
        0.50,
        0.07,
        "Service proxies—not water quality, emissions, ventilation, or behaviour",
        ha="center",
        va="center",
        fontsize=6.5,
        color=MUTED,
    )

    # e — four-state matrix.
    panel_label(ax_e, "e", x=-0.02, y=1.01)
    ax_e.text(0.02, 0.97, "Transparent four-state household exposure", fontsize=8.0, fontweight="semibold", va="top")
    ax_e.text(0.62, 0.82, "Energy gap", fontsize=6.5, fontweight="semibold", ha="center")
    ax_e.text(0.49, 0.76, "No", fontsize=6.5, ha="center")
    ax_e.text(0.76, 0.76, "Yes", fontsize=6.5, ha="center")
    ax_e.text(0.15, 0.48, "WASH gap", fontsize=6.5, fontweight="semibold", rotation=90, va="center")
    ax_e.text(0.27, 0.60, "No", fontsize=6.5, ha="center")
    ax_e.text(0.27, 0.31, "Yes", fontsize=6.5, ha="center")
    states = [
        (0.37, 0.49, "Adequate\nboth", GREY_LIGHT, GREY),
        (0.64, 0.49, "Energy-only\ngap", ORANGE_LIGHT, ORANGE),
        (0.37, 0.20, "WASH-only\ngap", BLUE_LIGHT, BLUE),
        (0.64, 0.20, "Double\ngap", TEAL_LIGHT, TEAL),
    ]
    for x, y, label, fill, edge in states:
        patch = FancyBboxPatch(
            (x, y),
            0.22,
            0.20,
            boxstyle="round,pad=0.012,rounding_size=0.025",
            facecolor=fill,
            edgecolor=edge,
            linewidth=0.9,
        )
        ax_e.add_patch(patch)
        ax_e.text(x + 0.11, y + 0.10, label, ha="center", va="center", fontsize=6.5, fontweight="semibold", color=edge)
    ax_e.text(0.37, 0.07, "Primary contrast: double gap vs all other classified households", fontsize=6.5, color=MUTED)

    # f — evidence chain and firewall.
    panel_label(ax_f, "f", x=-0.02, y=1.01)
    ax_f.text(0.02, 0.97, "Evidence chain and interpretation firewall", fontsize=8.0, fontweight="semibold", va="top")
    stages = [
        ("Survey models", "Adjusted PRs"),
        ("Random-effects synthesis", "Mean + prediction interval"),
        ("Diagnostics", "Sensitivity · ARI · control"),
        ("Cross-scale screen", "Concordance · mismatch"),
    ]
    y = 0.72
    for index, (title, body) in enumerate(stages):
        base.rounded_box(
            ax_f,
            0.08,
            y,
            0.84,
            0.13,
            facecolor=BLUE_LIGHT if index < 2 else TEAL_LIGHT,
            edgecolor=BLUE if index < 2 else TEAL,
            title=title,
            body=body,
            title_color=BLUE if index < 2 else TEAL,
            title_size=6.5,
            body_size=5.6,
        )
        if index < len(stages) - 1:
            base.arrow(ax_f, (0.50, y - 0.005), (0.50, y - 0.062))
        y -= 0.175
    boundary = FancyBboxPatch(
        (0.08, 0.015),
        0.84,
        0.105,
        boxstyle="round,pad=0.012,rounding_size=0.025",
        facecolor=ORANGE_LIGHT,
        edgecolor=ORANGE,
        linewidth=0.95,
    )
    ax_f.add_patch(boundary)
    ax_f.text(
        0.50,
        0.068,
        "Association and descriptive screening only\nNo intervention effect, prevented deaths, or ranking",
        ha="center",
        va="center",
        fontsize=6.5,
        color="#93420F",
        fontweight="semibold",
    )

    fig.subplots_adjust(left=0.055, right=0.985, bottom=0.045, top=0.975)
    save_source(timeline, "figure_1_survey_timeline.csv")
    return export_v3(fig, "figure_1_study_architecture")


def build_figure_2(
    preflight: pd.DataFrame,
    matched: pd.DataFrame,
) -> list[Path]:
    """Six formal panels, fifteen atomic views."""
    survey = (
        matched.merge(
            preflight[
                [
                    "survey_id",
                    "analysis_ready_count",
                    "adequate_count",
                    "wash_only_gap_count",
                    "energy_only_gap_count",
                    "double_gap_count",
                    "ari_strict_variable_available",
                ]
            ],
            on="survey_id",
            how="left",
            validate="one_to_one",
        )
        .sort_values(["country_iso3", "survey_year"])
        .reset_index(drop=True)
    )
    survey["label"] = survey.apply(lambda row: f"{row['country_name']} {int(row['survey_year'])}", axis=1)
    state_cols = ["adequate_count", "wash_only_gap_count", "energy_only_gap_count", "double_gap_count"]
    survey["state_total"] = survey[state_cols].sum(axis=1)
    for col in state_cols:
        survey[f"{col}_share"] = survey[col] / survey["state_total"]

    fig = plt.figure(figsize=(7.2, 8.85))
    outer = fig.add_gridspec(3, 1, height_ratios=[1.28, 0.67, 1.08], hspace=0.38)
    top = outer[0].subgridspec(1, 2, width_ratios=[0.92, 1.08], wspace=0.38)
    middle = outer[1].subgridspec(1, 2, width_ratios=[1.42, 0.58], wspace=0.30)
    bottom = outer[2].subgridspec(2, 5, hspace=0.90, wspace=0.30)

    ax_a = fig.add_subplot(top[0, 0])
    ax_b = fig.add_subplot(top[0, 1])
    c_grid = middle[0, 0].subgridspec(1, 2, wspace=0.36)
    ax_c1 = fig.add_subplot(c_grid[0, 0])
    ax_c2 = fig.add_subplot(c_grid[0, 1])
    ax_f = fig.add_subplot(middle[0, 1])
    axes_d = [fig.add_subplot(bottom[0, i]) for i in range(5)]
    axes_e = [fig.add_subplot(bottom[1, i]) for i in range(5)]

    # a — one survey-by-metric descriptive heatmap.
    heat_cols = [
        "strict_exposure_known_proportion",
        "weighted_double_gap_prevalence",
        "weighted_diarrhoea_prevalence",
        "weighted_strict_ari_prevalence",
    ]
    heat_labels = ["Strict\nknown", "Double\ngap", "Diarrhoea", "Strict\nARI"]
    heat = survey[heat_cols].to_numpy(dtype=float) * 100
    cmap = LinearSegmentedColormap.from_list("publication_blue", ["#F4F7F9", "#BFD9E9", BLUE])
    cmap.set_bad("#E5E8EA")
    heat_norm = mpl.colors.Normalize(vmin=0, vmax=100)
    for row in range(heat.shape[0]):
        for col in range(heat.shape[1]):
            value = heat[row, col]
            fill = "#E5E8EA" if np.isnan(value) else cmap(heat_norm(value))
            ax_a.add_patch(Rectangle((col - 0.5, row - 0.5), 1, 1, facecolor=fill, edgecolor="none"))
            text = "NA" if np.isnan(value) else f"{value:.1f}"
            color = MUTED if np.isnan(value) else ("white" if value >= 67 else INK)
            ax_a.text(col, row, text, ha="center", va="center", fontsize=6.5, color=color)
    ax_a.set_xlim(-0.5, heat.shape[1] - 0.5)
    ax_a.set_ylim(heat.shape[0] - 0.5, -0.5)
    ax_a.set_xticks(range(len(heat_labels)), heat_labels)
    ax_a.set_yticks(range(len(survey)), survey["label"], fontsize=6.5)
    ax_a.tick_params(length=0)
    ax_a.set_title("Survey landscape of measured support and outcomes (%)", loc="left", pad=7)
    panel_label(ax_a, "a", x=-0.19)
    for spine in ax_a.spines.values():
        spine.set_visible(False)
    colorbar_ax = ax_a.inset_axes([1.025, 0.0, 0.035, 1.0])
    for index in range(100):
        colorbar_ax.add_patch(
            Rectangle(
                (0, index),
                1,
                1,
                facecolor=cmap(heat_norm(index + 0.5)),
                edgecolor="none",
            )
        )
    colorbar_ax.set_xlim(0, 1)
    colorbar_ax.set_ylim(0, 100)
    colorbar_ax.set_xticks([])
    colorbar_ax.set_yticks([0, 20, 40, 60, 80, 100])
    colorbar_ax.yaxis.tick_right()
    colorbar_ax.tick_params(labelsize=6.5, width=0.5, length=2)

    # b — one stacked composition view; explicitly unweighted.
    y = np.arange(len(survey))
    left = np.zeros(len(survey))
    state_specs = [
        ("adequate_count_share", "Adequate in both", GREY_LIGHT, GREY, ""),
        ("wash_only_gap_count_share", "WASH-only gap", BLUE_LIGHT, BLUE, "/"),
        ("energy_only_gap_count_share", "Energy-only gap", ORANGE_LIGHT, ORANGE, "\\"),
        ("double_gap_count_share", "Double gap", TEAL_LIGHT, TEAL, "."),
    ]
    for col, label, fill, edge, hatch in state_specs:
        values = survey[col].to_numpy() * 100
        ax_b.barh(
            y,
            values,
            left=left,
            height=0.72,
            color=fill,
            edgecolor=edge,
            linewidth=0.45,
            hatch=hatch,
            label=label,
        )
        left += values
    ax_b.set_yticks(y, survey["label"], fontsize=6.5)
    ax_b.invert_yaxis()
    ax_b.set_xlim(0, 100)
    ax_b.set_xlabel("Share of strict analysis-ready records (%)")
    ax_b.set_title("Four-state composition (unweighted record counts)", loc="left", pad=7)
    panel_label(ax_b, "b", x=-0.18)
    ax_b.legend(loc="lower center", bbox_to_anchor=(0.5, -0.23), ncol=2, frameon=False, fontsize=6.5, columnspacing=0.9)
    ax_b.grid(axis="x", color=GRID, linewidth=0.4)
    ax_b.set_axisbelow(True)
    ax_b.spines["left"].set_visible(False)

    # c — two atomic views: eligible n and strict classification coverage.
    y_c = np.arange(len(survey))
    ax_c1.barh(y_c, survey["eligible_count"] / 1000, color=BLUE_LIGHT, edgecolor=BLUE, linewidth=0.45)
    ax_c1.invert_yaxis()
    ax_c1.set_yticks([])
    ax_c1.set_xlabel("Eligible children (thousands)")
    ax_c1.set_title("Sample support", loc="left", pad=6)
    panel_label(ax_c1, "c", x=-0.08)
    ax_c1.grid(axis="x", color=GRID, linewidth=0.4)
    ax_c1.set_axisbelow(True)
    ax_c2.barh(
        y_c,
        survey["strict_exposure_known_proportion"] * 100,
        color=PURPLE_LIGHT,
        edgecolor=PURPLE,
        linewidth=0.45,
    )
    ax_c2.invert_yaxis()
    ax_c2.set_xlim(60, 101)
    ax_c2.set_yticks([])
    ax_c2.set_xlabel("Strict exposure known (%)")
    ax_c2.set_title("Classification coverage", loc="left", pad=6)
    ax_c2.grid(axis="x", color=GRID, linewidth=0.4)
    ax_c2.set_axisbelow(True)

    # f — one availability matrix.
    availability = pd.DataFrame(
        {
            "Strict ARI": survey["ari_strict_variable_available"].astype(bool),
            "Primary model": survey["primary_pr"].notna(),
            "Cross-scale": survey["national_match_year_difference"].eq(0),
        }
    ).to_numpy(dtype=int)
    for row in range(availability.shape[0]):
        for col in range(availability.shape[1]):
            fill = TEAL_LIGHT if availability[row, col] else GREY_LIGHT
            ax_f.add_patch(Rectangle((col - 0.5, row - 0.5), 1, 1, facecolor=fill, edgecolor="none"))
            ax_f.text(col, row, "●" if availability[row, col] else "—", ha="center", va="center", fontsize=6.5, color=TEAL if availability[row, col] else GREY)
    ax_f.set_xlim(-0.5, availability.shape[1] - 0.5)
    ax_f.set_ylim(availability.shape[0] - 0.5, -0.5)
    ax_f.set_xticks(range(3), ["ARI", "Primary", "Cross-\nscale"])
    ax_f.set_yticks([])
    ax_f.tick_params(length=0)
    ax_f.set_title("Analysis availability", loc="left", pad=6)
    panel_label(ax_f, "f", x=-0.12)
    for spine in ax_f.spines.values():
        spine.set_visible(False)

    # d/e — ten country trajectory atomic views.
    for index, iso3 in enumerate(ISO3_ORDER):
        country = survey.loc[survey["country_iso3"].eq(iso3)].sort_values("survey_year")
        color = COUNTRY_COLORS[iso3]
        ax_d = axes_d[index]
        ax_e = axes_e[index]
        ax_d.plot(country["survey_year"], country["weighted_double_gap_prevalence"] * 100, color=color, marker=COUNTRY_MARKERS[iso3], linewidth=1.15, markersize=3.3)
        ax_e.plot(country["survey_year"], country["weighted_diarrhoea_prevalence"] * 100, color=color, marker=COUNTRY_MARKERS[iso3], linewidth=1.15, markersize=3.3)
        ax_d.set_title(COUNTRY_NAMES[iso3], fontsize=6.5, pad=4)
        ax_d.set_ylim(30, 102)
        ax_e.set_ylim(5, 24)
        for ax in (ax_d, ax_e):
            ax.set_xticks(country["survey_year"])
            ax.tick_params(axis="x", labelrotation=45, labelsize=6.5)
            ax.grid(axis="y", color=GRID, linewidth=0.38)
            ax.set_axisbelow(True)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
        if index == 0:
            ax_d.set_ylabel("Double gap (%)")
            ax_e.set_ylabel("Diarrhoea (%)")
            panel_label(ax_d, "d", x=-0.38, y=1.02)
            panel_label(ax_e, "e", x=-0.38, y=1.02)
        else:
            ax_d.set_yticklabels([])
            ax_e.set_yticklabels([])
    axes_d[0].text(0.0, 1.25, "Five country double-gap trajectories", transform=axes_d[0].transAxes, fontsize=7.7, fontweight="semibold", va="bottom")
    axes_e[0].text(0.0, 1.25, "Five country reported-diarrhoea trajectories", transform=axes_e[0].transAxes, fontsize=7.7, fontweight="semibold", va="bottom")

    fig.subplots_adjust(left=0.12, right=0.985, bottom=0.06, top=0.975)
    save_source(survey, "figure_2_survey_landscape.csv")
    save_source(
        survey[
            ["survey_id", "country_iso3", "survey_year", *state_cols, *[f"{col}_share" for col in state_cols]]
        ],
        "figure_2_state_composition.csv",
    )
    return export_v3(fig, "figure_2_survey_landscape")


def forest_points(
    ax: plt.Axes,
    labels: list[str],
    estimates: np.ndarray,
    lows: np.ndarray,
    highs: np.ndarray,
    *,
    primary_reference: float = 1.0,
    highlight: int | None = None,
    xlim: tuple[float, float] = (0.75, 1.55),
    xlabel: str = "Prevalence ratio",
    colors: list[str] | None = None,
) -> None:
    y = np.arange(len(labels))[::-1]
    for index, (estimate, low, high, y_value) in enumerate(zip(estimates, lows, highs, y)):
        active = highlight is not None and index == highlight
        color = colors[index] if colors is not None else (BLUE if active else INK)
        ax.errorbar(
            estimate,
            y_value,
            xerr=[[estimate - low], [high - estimate]],
            fmt="D" if active else "o",
            color=color,
            ecolor=color if active else GREY,
            elinewidth=1.15 if active else 0.8,
            capsize=2.0,
            capthick=0.9,
            markersize=4.4 if active else 3.2,
            zorder=3,
        )
    ax.axvline(primary_reference, color="#AAB3BA", linestyle=(0, (3, 2)), linewidth=0.7)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    ax.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    if xlim[0] >= 0.95:
        candidates = [1.0, 1.1, 1.2, 1.3]
    elif xlim[1] <= 1.35:
        candidates = [0.8, 1.0, 1.2]
    else:
        candidates = [0.8, 1.0, 1.2, 1.5]
    ticks = [value for value in candidates if xlim[0] <= value <= xlim[1]]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{value:g}" for value in ticks])
    ax.set_yticks(y, labels)
    ax.tick_params(axis="y", length=0, pad=4)
    ax.set_xlabel(xlabel)


def build_figure_3(
    estimates: pd.DataFrame,
    meta: pd.DataFrame,
    leave_survey: pd.DataFrame,
    leave_country: pd.DataFrame,
) -> list[Path]:
    """Six formal panels, twelve atomic views."""
    primary = (
        estimates.loc[
            estimates["model_id"].eq("primary_strict_v022") & estimates["status"].eq("PASS")
        ]
        .sort_values(["country_code", "survey_year"])
        .reset_index(drop=True)
    )
    pooled = meta.loc[
        meta["model_id"].eq("primary_strict_v022") & meta["method"].eq("REML")
    ].iloc[0]

    fig = plt.figure(figsize=(7.2, 8.75))
    outer = fig.add_gridspec(
        4,
        2,
        width_ratios=[1.22, 0.92],
        height_ratios=[0.53, 1.16, 0.74, 0.78],
        wspace=0.44,
        hspace=0.62,
    )
    ax_a = fig.add_subplot(outer[:3, 0])
    ax_b = fig.add_subplot(outer[0, 1])
    ax_d = fig.add_subplot(outer[1, 1])
    ax_e = fig.add_subplot(outer[2, 1])
    bottom = outer[3, :].subgridspec(1, 2, width_ratios=[1.58, 0.42], wspace=0.30)
    c_grid = bottom[0, 0].subgridspec(1, 5, wspace=0.28)
    axes_c = [fig.add_subplot(c_grid[0, index]) for index in range(5)]
    ax_f = fig.add_subplot(bottom[0, 1])

    # a — hero forest.
    labels: list[str] = []
    y_values: list[float] = []
    current_y = len(primary) + 1.4
    previous_country = None
    bands: list[tuple[float, float]] = []
    group_top = current_y
    for row in primary.itertuples():
        if previous_country is not None and row.country_code != previous_country:
            bands.append((group_top, current_y + 0.45))
            current_y -= 0.48
            group_top = current_y
        labels.append(survey_label(row.country_code, row.survey_year))
        y_values.append(current_y)
        current_y -= 1
        previous_country = row.country_code
    bands.append((group_top, current_y + 0.45))
    y = np.asarray(y_values)
    pooled_y = current_y - 0.45
    for index, (top, bottom_value) in enumerate(bands):
        if index % 2 == 1:
            ax_a.axhspan(bottom_value, top + 0.45, color=ROW_BAND, zorder=0)
    base.forest_axis(
        ax_a,
        labels,
        primary["pr"].to_numpy(),
        primary["ci_low"].to_numpy(),
        primary["ci_high"].to_numpy(),
        y,
        xlim=(0.55, 2.4),
        xlabel="Adjusted prevalence ratio",
    )
    ax_a.plot(
        [pooled["prediction_low"], pooled["prediction_high"]],
        [pooled_y, pooled_y],
        color=BLUE_LIGHT,
        linewidth=6.4,
        solid_capstyle="round",
        zorder=1,
    )
    ax_a.errorbar(
        pooled["pooled_pr"],
        pooled_y,
        xerr=[[pooled["pooled_pr"] - pooled["ci_low"]], [pooled["ci_high"] - pooled["pooled_pr"]]],
        fmt="D",
        color=BLUE,
        ecolor=BLUE,
        elinewidth=1.35,
        capsize=2.4,
        markersize=5.0,
        zorder=4,
    )
    ax_a.axhline(pooled_y + 0.55, color=GRID, linewidth=0.7)
    ax_a.set_yticks(np.r_[y, pooled_y], labels + ["Pooled REML"])
    ax_a.get_yticklabels()[-1].set_fontweight("semibold")
    ax_a.set_ylim(pooled_y - 1.1, y.max() + 0.65)
    ax_a.set_title("Survey-specific adjusted associations", loc="left", pad=8)
    panel_label(ax_a, "a", x=-0.16)
    ax_a.text(
        0.02,
        pooled_y - 0.48,
        f"Mean {pooled['pooled_pr']:.3f} ({pooled['ci_low']:.3f}–{pooled['ci_high']:.3f})",
        transform=ax_a.get_yaxis_transform(),
        fontsize=6.5,
        color=MUTED,
        va="top",
    )

    # b — one compact transportability interval.
    ax_b.axvline(1, color="#AAB3BA", linestyle=(0, (3, 2)), linewidth=0.7)
    ax_b.plot(
        [pooled["prediction_low"], pooled["prediction_high"]],
        [0, 0],
        color=BLUE_LIGHT,
        linewidth=10,
        solid_capstyle="round",
    )
    ax_b.errorbar(
        pooled["pooled_pr"],
        0,
        xerr=[[pooled["pooled_pr"] - pooled["ci_low"]], [pooled["ci_high"] - pooled["pooled_pr"]]],
        fmt="D",
        color=BLUE,
        ecolor=BLUE,
        elinewidth=1.4,
        capsize=3,
        markersize=5.3,
        zorder=4,
    )
    ax_b.set_xscale("log")
    ax_b.set_xlim(0.9, 1.43)
    ax_b.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    ax_b.set_yticks([])
    ax_b.set_xlabel("Survey-level prevalence ratio")
    ax_b.set_title("Pooled confidence and prediction intervals", loc="left", pad=8)
    panel_label(ax_b, "b", x=-0.12)
    ax_b.text(
        0.02,
        0.02,
        f"95% PI {pooled['prediction_low']:.3f}–{pooled['prediction_high']:.3f}\nincludes 1.0",
        transform=ax_b.transAxes,
        fontsize=6.5,
        color=MUTED,
        va="bottom",
    )
    ax_b.spines["left"].set_visible(False)

    # d — leave-one-survey-out.
    leave_survey_plot = leave_survey.copy()
    leave_survey_plot["survey_id"] = leave_survey_plot["model_id"].str.replace("leave_out_", "", regex=False)
    leave_survey_plot = leave_survey_plot.merge(
        primary[["survey_id", "country_code", "survey_year"]],
        on="survey_id",
        how="left",
        validate="one_to_one",
    ).sort_values(["country_code", "survey_year"])
    forest_points(
        ax_d,
        [f"− {survey_label(row.country_code, row.survey_year)}" for row in leave_survey_plot.itertuples()],
        leave_survey_plot["pooled_pr"].to_numpy(),
        leave_survey_plot["ci_low"].to_numpy(),
        leave_survey_plot["ci_high"].to_numpy(),
        primary_reference=float(pooled["pooled_pr"]),
        xlim=(1.0, 1.28),
        xlabel="Pooled PR after exclusion",
    )
    ax_d.set_title("Leave-one-survey-out influence", loc="left", pad=7)
    panel_label(ax_d, "d", x=-0.24)
    ax_d.axvline(1, color=GRID, linewidth=0.55)

    # e — leave-one-country-out.
    leave_country_plot = leave_country.copy()
    leave_country_plot["country_code"] = leave_country_plot["model_id"].str.replace("leave_out_country_", "", regex=False)
    leave_country_plot["country_name"] = leave_country_plot["country_code"].map(CODE_TO_NAME)
    leave_country_plot = leave_country_plot.sort_values("country_name")
    forest_points(
        ax_e,
        [f"− {name}" for name in leave_country_plot["country_name"]],
        leave_country_plot["pooled_pr"].to_numpy(),
        leave_country_plot["ci_low"].to_numpy(),
        leave_country_plot["ci_high"].to_numpy(),
        primary_reference=float(pooled["pooled_pr"]),
        xlim=(1.0, 1.26),
        xlabel="Pooled PR after exclusion",
    )
    ax_e.set_title("Leave-one-country-out influence", loc="left", pad=7)
    panel_label(ax_e, "e", x=-0.20)

    # c — five country prevalence facets.
    for index, code in enumerate(["KE", "LB", "NI", "NP", "ZM"]):
        country = primary.loc[primary["country_code"].eq(code)].sort_values("survey_year")
        ax = axes_c[index]
        ax.plot(country["survey_year"], country["weighted_prev_0"] * 100, color=GREY, marker="o", linewidth=1.0, markersize=3.0, label="Non-double")
        ax.plot(country["survey_year"], country["weighted_prev_1"] * 100, color=TEAL, marker="D", linewidth=1.0, markersize=3.0, label="Double gap")
        ax.set_title(CODE_TO_NAME[code], fontsize=6.5, pad=4)
        ax.set_ylim(5, 24)
        ax.set_xticks(country["survey_year"])
        ax.tick_params(axis="x", labelrotation=45, labelsize=6.5)
        ax.grid(axis="y", color=GRID, linewidth=0.38)
        ax.set_axisbelow(True)
        if index == 0:
            ax.set_ylabel("Weighted diarrhoea (%)")
            panel_label(ax, "c", x=-0.42, y=1.03)
        else:
            ax.set_yticklabels([])
        clean_axis(ax)
    axes_c[0].text(0, 1.13, "Five country prevalence profiles by exposure group", transform=axes_c[0].transAxes, fontsize=7.4, fontweight="semibold", va="bottom")
    handles = [
        Line2D([0], [0], color=GREY, marker="o", linewidth=1, markersize=3, label="Non-double"),
        Line2D([0], [0], color=TEAL, marker="D", linewidth=1, markersize=3, label="Double gap"),
    ]
    axes_c[2].legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(1.72, 1.18),
        ncol=2,
        frameon=False,
        fontsize=6.5,
        columnspacing=0.8,
        handletextpad=0.4,
    )

    # f — three evidence tiles inside one formal panel.
    ax_f.set_xlim(0, 1)
    ax_f.set_ylim(0, 1)
    ax_f.axis("off")
    panel_label(ax_f, "f", x=-0.10, y=1.02)
    ax_f.text(0, 1.02, "Meta-analysis evidence", fontsize=7.6, fontweight="semibold", va="bottom")
    tiles = [
        ("Pooled PR", f"{pooled['pooled_pr']:.3f}\n95% CI {pooled['ci_low']:.3f}–{pooled['ci_high']:.3f}", BLUE_LIGHT, BLUE),
        ("Heterogeneity", f"I² {pooled['i2']:.1f}%\nτ² {pooled['tau2']:.4f}", GREY_LIGHT, GREY),
        ("Cochran Q", f"{pooled['q']:.2f}\np = {pooled['q_p']:.3f}", TEAL_LIGHT, TEAL),
    ]
    for index, (title, body, fill, edge) in enumerate(tiles):
        base.rounded_box(
            ax_f,
            0.02,
            0.69 - index * 0.33,
            0.96,
            0.25,
            facecolor=fill,
            edgecolor=edge,
            title=title,
            body=body,
            title_color=edge,
            title_size=6.2,
            body_size=5.4,
        )

    fig.subplots_adjust(left=0.17, right=0.985, bottom=0.055, top=0.975)
    save_source(primary, "figure_3_primary_survey_estimates.csv")
    save_source(leave_survey_plot, "figure_3_leave_one_survey_out.csv")
    save_source(leave_country_plot, "figure_3_leave_one_country_out.csv")
    save_source(pd.DataFrame([pooled]), "figure_3_primary_meta_summary.csv")
    return export_v3(fig, "figure_3_primary_association")


def build_figure_4(
    meta: pd.DataFrame,
    bounds: pd.DataFrame,
    secondary: pd.DataFrame,
    *,
    journal_clean: bool = False,
) -> list[Path]:
    """Six formal panels, twelve atomic views."""
    primary = meta.loc[meta["model_id"].eq("primary_strict_v022") & meta["method"].eq("REML")].iloc[0]
    fig = plt.figure(figsize=(7.2, 8.20))
    outer = fig.add_gridspec(
        3,
        2,
        width_ratios=[1.03, 0.97],
        height_ratios=[1.06, 0.88, 0.91],
        hspace=0.72,
        wspace=0.46,
    )
    ax_a = fig.add_subplot(outer[0, 0])
    ax_b = fig.add_subplot(outer[0, 1])
    ax_c = fig.add_subplot(outer[1, 0])
    ax_d = fig.add_subplot(outer[1, 1])
    ax_e = fig.add_subplot(outer[2, 0])
    ax_f = fig.add_subplot(outer[2, 1])

    # a — five prespecified robustness estimates.
    robustness_specs = [
        ("primary_strict_v022", "Primary"),
        ("primary_strict_v022_pm", "Paule–Mandel"),
        ("broad_water_v022", "Broad water"),
        ("wealth_replacement_v022", "DHS wealth"),
        ("no_ses_v022", "No SES score"),
        ("primary_strict_v023", "v023 strata"),
    ]
    robustness = meta.set_index("model_id").loc[[key for key, _ in robustness_specs]].reset_index()
    robustness["label"] = [label for _, label in robustness_specs]
    forest_points(
        ax_a,
        robustness["label"].tolist(),
        robustness["pooled_pr"].to_numpy(),
        robustness["ci_low"].to_numpy(),
        robustness["ci_high"].to_numpy(),
        highlight=0,
        xlim=(0.95, 1.32),
        xlabel="Pooled prevalence ratio",
    )
    ax_a.set_title("Prespecified robustness analyses", loc="left", pad=8)
    panel_label(ax_a, "a", x=-0.17)

    # b — two classification-extreme atomic views shown for all surveys.
    bounds_plot = bounds.copy()
    bounds_plot["label"] = bounds_plot.apply(lambda row: survey_label(row["country_code"], row["survey_year"]), axis=1)
    pivot = bounds_plot.pivot(index="label", columns="scenario", values="unadjusted_risk_ratio")
    order = (
        bounds_plot[["label", "country_code", "survey_year"]]
        .drop_duplicates()
        .sort_values(["country_code", "survey_year"])["label"]
        .tolist()
    )
    pivot = pivot.loc[order]
    y_b = np.arange(len(pivot))[::-1]
    scenario_low = pivot["all_unknown_to_non_double"].to_numpy()
    scenario_high = pivot["all_unknown_to_double"].to_numpy()
    for y_value, low_value, high_value in zip(y_b, scenario_low, scenario_high):
        ax_b.plot([low_value, high_value], [y_value, y_value], color=GRID, linewidth=1.0, zorder=1)
    ax_b.scatter(scenario_low, y_b, color=PURPLE, marker="o", s=16, label="Unknown → non-double", zorder=3)
    ax_b.scatter(scenario_high, y_b, color=ORANGE, marker="s", s=16, label="Unknown → double", zorder=3)
    ax_b.axvline(1, color="#AAB3BA", linestyle=(0, (3, 2)), linewidth=0.7)
    ax_b.set_xscale("log")
    ax_b.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    lower = float(np.nanmin([scenario_low.min(), scenario_high.min()])) * 0.92
    upper = float(np.nanmax([scenario_low.max(), scenario_high.max()])) * 1.08
    ax_b.set_xlim(max(0.45, lower), min(3.0, upper))
    if journal_clean:
        ticks = [
            value
            for value in [0.6, 0.8, 1.0, 1.5, 2.0]
            if ax_b.get_xlim()[0] <= value <= ax_b.get_xlim()[1]
        ]
        ax_b.set_xticks(ticks)
        ax_b.set_xticklabels([f"{value:g}" for value in ticks])
    ax_b.set_yticks(y_b, pivot.index, fontsize=6.5)
    ax_b.tick_params(axis="y", length=0, pad=3)
    ax_b.set_xlabel("Unadjusted classification-extreme risk ratio")
    ax_b.set_title("Unknown-exposure assignment extremes", loc="left", pad=8)
    panel_label(ax_b, "b", x=-0.24)
    ax_b.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, -0.38),
        ncol=2,
        frameon=False,
        fontsize=6.5,
        columnspacing=0.8,
        handletextpad=0.4,
    )

    # c — two diagnostic outcome atomic views.
    diagnostics_specs = [
        ("strict_ari_v022", "Strict ARI"),
        ("negative_control_child_sex_v022", "Child-sex control"),
    ]
    diagnostics = meta.set_index("model_id").loc[[key for key, _ in diagnostics_specs]].reset_index()
    diagnostics["label"] = [label for _, label in diagnostics_specs]
    forest_points(
        ax_c,
        diagnostics["label"].tolist(),
        diagnostics["pooled_pr"].to_numpy(),
        diagnostics["ci_low"].to_numpy(),
        diagnostics["ci_high"].to_numpy(),
        xlim=(0.72, 1.30),
        xlabel="Pooled prevalence ratio",
        colors=[GREY, GREY],
    )
    ax_c.set_title("Outcome and negative-control diagnostics", loc="left", pad=8)
    panel_label(ax_c, "c", x=-0.17)
    ax_c.text(
        0.05,
        0.48,
        "Both 95% CIs include 1.0",
        transform=ax_c.transAxes,
        ha="left",
        va="center",
        fontsize=6.5,
        color=MUTED,
        bbox={"boxstyle": "round,pad=0.16", "facecolor": "white", "edgecolor": "none", "alpha": 0.90},
    )

    # d — three four-state contrasts.
    four_specs = [
        ("four_state_wash_only_gap_vs_adequate", "WASH-only gap"),
        ("four_state_energy_only_gap_vs_adequate", "Energy-only gap"),
        ("four_state_double_gap_vs_adequate", "Double gap"),
    ]
    four = meta.set_index("model_id").loc[[key for key, _ in four_specs]].reset_index()
    four["label"] = [label for _, label in four_specs]
    four = four.merge(
        secondary.rename(columns={"test_id": "model_id"})[["model_id", "p_fdr"]],
        on="model_id",
        how="left",
        validate="one_to_one",
    )
    four_colors = [BLUE, ORANGE, TEAL]
    forest_points(
        ax_d,
        [
            (
                f"{row.label} · q={row.p_fdr:.3f}"
                if journal_clean
                else f"{row.label} · FDR p={row.p_fdr:.3f}"
            )
            for row in four.itertuples()
        ],
        four["pooled_pr"].to_numpy(),
        four["ci_low"].to_numpy(),
        four["ci_high"].to_numpy(),
        xlim=(0.80, 1.78),
        xlabel="PR vs adequate in both domains",
        colors=four_colors,
    )
    ax_d.set_title("Four-state decomposition", loc="left", pad=8)
    panel_label(ax_d, "d", x=-0.24)
    ax_d.get_yticklabels()[-1].set_fontweight("semibold")
    ax_d.get_yticklabels()[-1].set_color(TEAL)

    # e — urban, rural, residence interaction, and child-age evidence.
    subgroup_specs = [
        ("residence_urban_v022", "Urban"),
        ("residence_rural_v022", "Rural"),
        ("residence_interaction_v022", "Residence interaction"),
    ]
    subgroup = meta.set_index("model_id").loc[[key for key, _ in subgroup_specs]].reset_index()
    subgroup["label"] = [label for _, label in subgroup_specs]
    forest_points(
        ax_e,
        subgroup["label"].tolist(),
        subgroup["pooled_pr"].to_numpy(),
        subgroup["ci_low"].to_numpy(),
        subgroup["ci_high"].to_numpy(),
        xlim=(0.68, 1.55),
        xlabel="PR or ratio of PRs",
        colors=[BLUE, TEAL, GREY],
    )
    age_row = secondary.loc[
        secondary["test_id"].eq("child_age_global_interaction_fisher")
    ].iloc[0]
    ax_e.text(
        0.98,
        0.06,
        (
            f"Child-age global interaction\nq = {age_row['p_fdr']:.3f}"
            if journal_clean
            else f"Child-age global interaction\nFDR p = {age_row['p_fdr']:.3f}"
        ),
        transform=ax_e.transAxes,
        fontsize=6.5,
        color=MUTED,
        ha="right",
        va="bottom",
        bbox={"boxstyle": "round,pad=0.18", "facecolor": "white", "edgecolor": "none", "alpha": 0.88},
    )
    ax_e.set_title("Subgroup and interaction evidence", loc="left", pad=8)
    panel_label(ax_e, "e", x=-0.17)

    # f — one FDR matrix with five decision rows.
    fdr = secondary.copy()
    label_map = {
        "four_state_wash_only_gap_vs_adequate": "WASH-only vs adequate",
        "four_state_energy_only_gap_vs_adequate": "Energy-only vs adequate",
        "four_state_double_gap_vs_adequate": "Double gap vs adequate",
        "residence_interaction_v022": "Residence interaction",
        "child_age_global_interaction_fisher": "Child-age interaction",
    }
    fdr["label"] = fdr["test_id"].map(label_map)
    fdr["decision"] = np.where(fdr["p_fdr"] < 0.05, 1, 0)
    matrix = np.c_[fdr["p_value"].to_numpy(), fdr["p_fdr"].to_numpy()]
    cmap = LinearSegmentedColormap.from_list("pmap", [TEAL, TEAL_LIGHT, GREY_LIGHT])
    p_norm = mpl.colors.Normalize(vmin=0, vmax=0.5)
    for row in range(len(fdr)):
        for col in range(2):
            value = matrix[row, col]
            ax_f.add_patch(
                Rectangle(
                    (col - 0.5, row - 0.5),
                    1,
                    1,
                    facecolor=cmap(p_norm(value)),
                    edgecolor="none",
                )
            )
            ax_f.text(col, row, f"{value:.3f}", ha="center", va="center", fontsize=6.5, color="white" if value < 0.08 else INK, fontweight="semibold" if (col == 1 and value < 0.05) else "normal")
        if not journal_clean:
            edge = TEAL if fdr.iloc[row]["decision"] else GREY
            symbol = "PASS" if fdr.iloc[row]["decision"] else "NS"
            ax_f.text(2.05, row, symbol, va="center", ha="left", fontsize=6.5, color=edge, fontweight="semibold")
    ax_f.set_xlim(-0.5, 1.5 if journal_clean else 2.55)
    ax_f.set_ylim(len(fdr) - 0.5, -0.5)
    ax_f.set_xticks(
        [0, 1],
        ["Raw p", "BH-adjusted p"] if journal_clean else ["Raw p", "FDR p"],
    )
    ax_f.set_yticks(range(len(fdr)), fdr["label"], fontsize=6.5)
    ax_f.tick_params(length=0)
    ax_f.set_title(
        "Multiplicity-adjusted secondary results" if journal_clean else "False-discovery-rate decisions",
        loc="left",
        pad=8,
    )
    panel_label(ax_f, "f", x=-0.24)
    for spine in ax_f.spines.values():
        spine.set_visible(False)

    if not journal_clean:
        fig.text(
            0.50,
            0.015,
            "Robustness, null diagnostics, and FDR control constrain interpretation; they do not establish causality or biological synergy.",
            ha="center",
            va="bottom",
            fontsize=6.5,
            color="#93420F",
        )
    fig.subplots_adjust(
        left=0.18,
        right=0.985,
        bottom=0.060 if journal_clean else 0.095,
        top=0.975,
    )
    save_source(robustness, "figure_4_robustness.csv")
    save_source(bounds_plot, "figure_4_unknown_assignment_extremes.csv")
    save_source(diagnostics, "figure_4_diagnostic_outcomes.csv")
    save_source(four, "figure_4_four_state_fdr.csv")
    save_source(subgroup, "figure_4_subgroup_interactions.csv")
    save_source(fdr, "figure_4_fdr_decisions.csv")
    return export_v3(fig, "figure_4_robustness_diagnostics")


def scatter_trajectory(
    ax: plt.Axes,
    matched: pd.DataFrame,
    *,
    x: str,
    y: str,
    xlabel: str,
    ylabel: str,
    title: str,
    panel: str,
    xlog: bool = False,
) -> tuple[float, int]:
    for iso3 in ISO3_ORDER:
        country = matched.loc[matched["country_iso3"].eq(iso3), [x, y, "survey_year"]].dropna().sort_values("survey_year")
        if country.empty:
            continue
        ax.plot(
            country[x],
            country[y],
            color=COUNTRY_COLORS[iso3],
            marker=COUNTRY_MARKERS[iso3],
            linestyle=COUNTRY_STYLES[iso3],
            linewidth=1.0,
            markersize=3.5,
            alpha=0.95,
        )
    rho, n = base.spearman_rho(matched, x, y)
    if xlog:
        ax.set_xscale("log")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(f"{title}\nρ = {rho:.3f}, n = {n}", loc="left", pad=7, linespacing=1.35)
    panel_label(ax, panel, x=-0.12, y=1.33)
    clean_axis(ax, grid=True)
    return rho, n


def build_figure_5(
    matched: pd.DataFrame,
    intervals: pd.DataFrame,
) -> list[Path]:
    """Seven formal panels, eleven atomic views."""
    fig = plt.figure(figsize=(7.2, 8.85))
    outer = fig.add_gridspec(3, 1, height_ratios=[1.22, 0.94, 0.69], hspace=0.50)
    top = outer[0].subgridspec(2, 2, hspace=0.84, wspace=0.43)
    middle = outer[1].subgridspec(1, 2, width_ratios=[0.92, 1.08], wspace=0.42)
    bottom = outer[2].subgridspec(1, 5, wspace=0.30)
    ax_a = fig.add_subplot(top[0, 0])
    ax_b = fig.add_subplot(top[0, 1])
    ax_c = fig.add_subplot(top[1, 0])
    ax_d = fig.add_subplot(top[1, 1])
    ax_e = fig.add_subplot(middle[0, 0])
    ax_f = fig.add_subplot(middle[0, 1])
    axes_g = [fig.add_subplot(bottom[0, index]) for index in range(5)]

    correlations = []
    for specification in [
        {
            "ax": ax_a,
            "x": "national_dual_service_gap",
            "y": "weighted_double_gap_prevalence",
            "xlabel": "National dual-service gap (%)",
            "ylabel": "Household double gap (proportion)",
            "title": "Infrastructure concordance",
            "panel": "a",
            "xlog": False,
        },
        {
            "ax": ax_b,
            "x": "diarrhoeal_death_rate_per_100k",
            "y": "weighted_diarrhoea_prevalence",
            "xlabel": "Diarrhoeal death rate per 100,000",
            "ylabel": "Reported diarrhoea (proportion)",
            "title": "Diarrhoea–mortality concordance",
            "panel": "b",
            "xlog": True,
        },
        {
            "ax": ax_c,
            "x": "lri_death_rate_per_100k",
            "y": "weighted_strict_ari_prevalence",
            "xlabel": "LRI death rate per 100,000",
            "ylabel": "Strict ARI proxy (proportion)",
            "title": "ARI–LRI concordance",
            "panel": "c",
            "xlog": True,
        },
        {
            "ax": ax_d,
            "x": "diarrhoeal_death_rate_per_100k",
            "y": "primary_log_pr",
            "xlabel": "Diarrhoeal death rate per 100,000",
            "ylabel": "Survey log prevalence ratio",
            "title": "Association–mortality concordance",
            "panel": "d",
            "xlog": True,
        },
    ]:
        rho, n = scatter_trajectory(specification.pop("ax"), matched, **specification)
        correlations.append({"comparison": specification["title"], "rho": rho, "n": n})

    fig.legend(
        handles=country_handles(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.995),
        ncol=5,
        frameon=False,
        handlelength=2.0,
        columnspacing=1.0,
    )

    # e — one correlation evidence panel.
    correlation = pd.DataFrame(correlations)
    y_e = np.arange(len(correlation))[::-1]
    ax_e.axvline(0, color="#AAB3BA", linewidth=0.7)
    for y_value, row in zip(y_e, correlation.itertuples()):
        color = TEAL if row.rho > 0.5 else GREY
        ax_e.hlines(y_value, 0, row.rho, color=color, linewidth=2.0)
        ax_e.scatter(row.rho, y_value, s=28, color=TEAL if row.rho > 0.5 else INK, zorder=3)
        ax_e.text(
            0.98,
            y_value,
            f"ρ={row.rho:.3f} · n={row.n}",
            transform=ax_e.get_yaxis_transform(),
            ha="right",
            va="center",
            fontsize=6.5,
            color=TEAL if row.rho > 0.5 else MUTED,
            fontweight="semibold" if row.rho > 0.5 else "normal",
        )
    ax_e.set_xlim(-0.25, 1.0)
    ax_e.set_yticks(y_e, ["Infrastructure", "Diarrhoea–mortality", "ARI–LRI", "PR–mortality"], fontsize=6.5)
    ax_e.tick_params(axis="y", length=0)
    ax_e.set_xlabel("Spearman rank correlation")
    ax_e.set_title("Four descriptive cross-scale checks", loc="left", pad=8)
    panel_label(ax_e, "e", x=-0.18)
    ax_e.spines["left"].set_visible(False)

    # f — one interval matrix.
    interval_labels = [f"{row.country_iso3} {int(row.start_year)}–{int(row.end_year)}" for row in intervals.itertuples()]
    ax_f.set_xlim(-0.45, 1.45)
    ax_f.set_ylim(len(intervals) - 0.35, -0.65)
    for row_index in range(len(intervals)):
        if row_index % 2 == 1:
            ax_f.axhspan(row_index - 0.5, row_index + 0.5, color=ROW_BAND, zorder=0)
    for row_index, row in intervals.reset_index(drop=True).iterrows():
        for column_index, column in enumerate(["infrastructure_direction", "outcome_direction"]):
            status = row[column]
            if status == "aligned":
                fill, edge, text_color, label = TEAL_LIGHT, TEAL, TEAL, "A"
            elif status == "mismatched":
                fill, edge, text_color, label = ORANGE_LIGHT, ORANGE, "#93420F", "M"
            else:
                fill, edge, text_color, label = GREY_LIGHT, GREY, MUTED, "—"
            chip = FancyBboxPatch(
                (column_index - 0.17, row_index - 0.26),
                0.34,
                0.52,
                boxstyle="round,pad=0.02,rounding_size=0.07",
                facecolor=fill,
                edgecolor=edge,
                linewidth=0.75,
            )
            ax_f.add_patch(chip)
            ax_f.text(column_index, row_index, label, ha="center", va="center", fontsize=6.5, color=text_color, fontweight="bold")
    ax_f.set_xticks([0, 1], ["Infrastructure", "Outcome"])
    ax_f.set_yticks(np.arange(len(intervals)), interval_labels)
    ax_f.tick_params(axis="x", top=True, labeltop=True, bottom=False, labelbottom=False)
    ax_f.tick_params(axis="y", length=0, pad=3, labelsize=6.5)
    for spine in ax_f.spines.values():
        spine.set_visible(False)
    aligned_infra = int(intervals["infrastructure_direction"].eq("aligned").sum())
    aligned_outcome = int(intervals["outcome_direction"].eq("aligned").sum())
    ax_f.set_title(
        f"Direction concordance across intervals\nInfrastructure {aligned_infra}/11 · outcome {aligned_outcome}/11 aligned",
        loc="left",
        pad=8,
        fontsize=7.1,
        linespacing=1.35,
    )
    panel_label(ax_f, "f", x=-0.20)
    ax_f.legend(
        handles=[
            Patch(facecolor=TEAL_LIGHT, edgecolor=TEAL, label="A aligned"),
            Patch(facecolor=ORANGE_LIGHT, edgecolor=ORANGE, label="M mismatched"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, -0.17),
        ncol=2,
        frameon=False,
        fontsize=6.5,
    )

    # g — five infrastructure trajectory atomic views.
    for index, iso3 in enumerate(ISO3_ORDER):
        country = matched.loc[matched["country_iso3"].eq(iso3)].sort_values("survey_year")
        ax = axes_g[index]
        ax.plot(country["survey_year"], country["weighted_double_gap_prevalence"] * 100, marker=COUNTRY_MARKERS[iso3], color=COUNTRY_COLORS[iso3], linewidth=1.1, markersize=3.1, label="Household")
        ax.plot(country["survey_year"], country["national_dual_service_gap"], marker="o", color=GREY, linestyle="--", linewidth=0.95, markersize=2.7, label="National")
        ax.set_title(COUNTRY_NAMES[iso3], fontsize=6.5, pad=4)
        ax.set_ylim(20, 102)
        ax.set_xticks(country["survey_year"])
        ax.tick_params(axis="x", labelrotation=45, labelsize=6.5)
        ax.grid(axis="y", color=GRID, linewidth=0.36)
        ax.set_axisbelow(True)
        if index == 0:
            ax.set_ylabel("Gap (%)")
            panel_label(ax, "g", x=-0.40, y=1.03)
        else:
            ax.set_yticklabels([])
        clean_axis(ax)
    axes_g[0].text(0, 1.15, "Five country household–national infrastructure trajectories", transform=axes_g[0].transAxes, fontsize=7.4, fontweight="semibold", va="bottom")
    axes_g[0].legend(loc="lower left", bbox_to_anchor=(0.01, 0.02), frameon=False, fontsize=6.5)

    fig.text(
        0.50,
        0.012,
        "Repeated observations are non-independent. These panels assess descriptive concordance, not external validation, causal effects, or country performance.",
        ha="center",
        va="bottom",
        fontsize=6.5,
        color="#93420F",
    )
    fig.subplots_adjust(left=0.13, right=0.985, bottom=0.060, top=0.895)
    save_source(matched, "figure_5_cross_scale_matched_summaries.csv")
    save_source(correlation, "figure_5_cross_scale_correlations.csv")
    save_source(intervals, "figure_5_interval_concordance.csv")
    return export_v3(fig, "figure_5_cross_scale_concordance")


def build_extended_data_figure_1(matched: pd.DataFrame) -> list[Path]:
    """Ten country small plots: five infrastructure and five health trajectories."""
    fig, axes = plt.subplots(2, 5, figsize=(7.2, 5.55), gridspec_kw={"hspace": 0.78, "wspace": 0.35})
    letters = list("abcdefghij")
    for index, iso3 in enumerate(ISO3_ORDER):
        country = matched.loc[matched["country_iso3"].eq(iso3)].sort_values("survey_year")
        ax_top = axes[0, index]
        ax_bottom = axes[1, index]

        ax_top.plot(
            country["survey_year"],
            country["weighted_double_gap_prevalence"] * 100,
            color=COUNTRY_COLORS[iso3],
            marker=COUNTRY_MARKERS[iso3],
            linewidth=1.15,
            markersize=3.2,
            label="Household double gap",
        )
        ax_top.plot(
            country["survey_year"],
            country["national_dual_service_gap"],
            color=GREY,
            marker="o",
            linestyle="--",
            linewidth=1.0,
            markersize=2.8,
            label="National dual gap",
        )
        ax_top.set_title(COUNTRY_NAMES[iso3], fontsize=7.0, pad=5, fontweight="semibold")
        ax_top.set_ylim(20, 102)
        ax_top.set_xticks(country["survey_year"])
        ax_top.tick_params(axis="x", labelrotation=45, labelsize=6.5)
        ax_top.grid(axis="y", color=GRID, linewidth=0.38)
        ax_top.set_axisbelow(True)
        panel_label(ax_top, letters[index], x=-0.25, y=1.03)
        if index == 0:
            ax_top.set_ylabel("Infrastructure gap (%)")
        else:
            ax_top.set_yticklabels([])
        clean_axis(ax_top)

        health = country[["diarrhoeal_death_rate_per_100k", "weighted_diarrhoea_prevalence", "survey_year"]].dropna()
        ax_bottom.plot(
            health["diarrhoeal_death_rate_per_100k"],
            health["weighted_diarrhoea_prevalence"] * 100,
            color=COUNTRY_COLORS[iso3],
            marker=COUNTRY_MARKERS[iso3],
            linewidth=1.15,
            markersize=3.3,
        )
        annotation_positions = [
            (4, 6, "left", "bottom"),
            (-4, 6, "right", "bottom"),
            (4, -10, "left", "top"),
            (-4, -10, "right", "top"),
        ]
        for annotation_index, (_, row) in enumerate(health.iterrows()):
            x_offset, y_offset, horizontal_alignment, vertical_alignment = annotation_positions[
                annotation_index % len(annotation_positions)
            ]
            if row["diarrhoeal_death_rate_per_100k"] > 350:
                x_offset, horizontal_alignment = -4, "right"
            elif row["diarrhoeal_death_rate_per_100k"] < 70:
                x_offset, horizontal_alignment = 4, "left"
            if row["weighted_diarrhoea_prevalence"] * 100 < 8:
                y_offset, vertical_alignment = 6, "bottom"
            ax_bottom.annotate(
                str(int(row["survey_year"])),
                (row["diarrhoeal_death_rate_per_100k"], row["weighted_diarrhoea_prevalence"] * 100),
                xytext=(x_offset, y_offset),
                textcoords="offset points",
                fontsize=6.5,
                color=COUNTRY_COLORS[iso3],
                ha=horizontal_alignment,
                va=vertical_alignment,
            )
        ax_bottom.set_xscale("log")
        ax_bottom.set_xlim(45, 550)
        ax_bottom.set_xticks([50, 100, 500], ["50", "100", "500"])
        ax_bottom.xaxis.set_minor_locator(mpl.ticker.NullLocator())
        ax_bottom.tick_params(axis="x", labelsize=6.5)
        ax_bottom.set_ylim(5, 24)
        ax_bottom.set_xlabel("Diarrhoeal deaths\nper 100,000")
        panel_label(ax_bottom, letters[index + 5], x=-0.25, y=1.03)
        if index == 0:
            ax_bottom.set_ylabel("Reported diarrhoea (%)")
        else:
            ax_bottom.set_yticklabels([])
        clean_axis(ax_bottom, grid=True)

    axes[0, 0].text(0, 1.20, "Country-specific household and national infrastructure trajectories", transform=axes[0, 0].transAxes, fontsize=7.7, fontweight="semibold", va="bottom")
    axes[1, 0].text(0, 1.20, "Country-specific morbidity–mortality trajectories", transform=axes[1, 0].transAxes, fontsize=7.7, fontweight="semibold", va="bottom")
    legend_handles, legend_labels = axes[0, -1].get_legend_handles_labels()
    fig.legend(
        legend_handles,
        legend_labels,
        loc="upper right",
        bbox_to_anchor=(0.985, 0.987),
        frameon=False,
        fontsize=6.5,
    )
    fig.text(
        0.5,
        0.014,
        "Countries are shown alphabetically with shared axes. Profiles support case selection only; they are not rankings or programme scores.",
        ha="center",
        va="bottom",
        fontsize=6.5,
        color="#93420F",
    )
    fig.subplots_adjust(left=0.10, right=0.985, bottom=0.18, top=0.88)
    save_source(matched, "extended_data_figure_1_country_profiles.csv")
    return export_v3(fig, "extended_data_figure_1_country_profiles")


def build_panel_inventory() -> dict:
    return {
        "figure_1": {"formal_panels": 6, "atomic_views": 13},
        "figure_2": {"formal_panels": 6, "atomic_views": 15},
        "figure_3": {"formal_panels": 6, "atomic_views": 12},
        "figure_4": {"formal_panels": 6, "atomic_views": 12},
        "figure_5": {"formal_panels": 7, "atomic_views": 11},
        "extended_data_figure_1": {"formal_panels": 10, "atomic_views": 10},
    }


def main() -> None:
    configure_style()
    FIGURES.mkdir(parents=True, exist_ok=True)
    SOURCE.mkdir(parents=True, exist_ok=True)
    base.OUTPUT = OUTPUT
    base.FIGURES = FIGURES
    base.SOURCE = SOURCE

    preflight = pd.read_csv(PRE / "survey_preflight.csv")
    matched = pd.read_csv(CROSS / "survey_cross_scale_match.csv")
    estimates = pd.read_csv(RESULTS / "survey_model_estimates.csv")
    meta = pd.read_csv(RESULTS / "meta_analysis_summary.csv")
    leave_survey = pd.read_csv(RESULTS / "leave_one_survey_out.csv")
    leave_country = pd.read_csv(RESULTS / "leave_one_country_out.csv")
    bounds = pd.read_csv(CROSS / "unknown_exposure_assignment_bounds.csv")
    secondary = pd.read_csv(RESULTS / "secondary_tests_fdr.csv")
    intervals = pd.read_csv(CROSS / "interval_concordance.csv")

    outputs: list[Path] = []
    outputs.extend(build_figure_1(preflight, matched))
    outputs.extend(build_figure_2(preflight, matched))
    outputs.extend(build_figure_3(estimates, meta, leave_survey, leave_country))
    outputs.extend(build_figure_4(meta, bounds, secondary))
    outputs.extend(build_figure_5(matched, intervals))
    outputs.extend(build_extended_data_figure_1(matched))

    panel_inventory = build_panel_inventory()
    (OUTPUT / "panel_inventory.json").write_text(json.dumps(panel_inventory, indent=2) + "\n", encoding="utf-8")

    figure_files = [
        {
            "path": str(path.relative_to(ROOT)),
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
        for path in sorted(outputs)
    ]
    source_files = [
        {
            "path": str(path.relative_to(ROOT)),
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
        for path in sorted(SOURCE.glob("*.csv"))
    ]
    manifest = {
        "backend": "Python/matplotlib/Pillow only",
        "new_inferential_analysis": False,
        "panel_inventory": panel_inventory,
        "figure_files": figure_files,
        "source_files": source_files,
    }
    (OUTPUT / "figure_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"PASS_PUBLICATION_V3 built {len(figure_files)} figure files and "
        f"{len(source_files)} source-data files in {OUTPUT}"
    )


if __name__ == "__main__":
    main()
