#!/usr/bin/env python3
"""Build the submission-focused DHS figure set without new analysis.

Publication v4 retains the locked source summaries and visual vocabulary from
publication v3, but reduces redundant panels, makes Figure 3 the dominant
evidence figure, and removes internal QA wording from Figure 4.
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

import build_dhs_publication_figures_v3 as v3


ROOT = Path(__file__).resolve().parents[1]
PRE = ROOT / "reports/dhs_cross_scale/preflight"
RESULTS = ROOT / "reports/dhs_cross_scale/results"
CROSS = ROOT / "reports/dhs_cross_scale/cross_scale"
OUTPUT = ROOT / "reports/dhs_cross_scale/publication_v4"
FIGURES = OUTPUT / "figures"
SOURCE = OUTPUT / "source_data"

INK = v3.INK
MUTED = v3.MUTED
GRID = v3.GRID
ROW_BAND = v3.ROW_BAND
BLUE = v3.BLUE
BLUE_LIGHT = v3.BLUE_LIGHT
TEAL = v3.TEAL
TEAL_LIGHT = v3.TEAL_LIGHT
ORANGE = v3.ORANGE
ORANGE_LIGHT = v3.ORANGE_LIGHT
PURPLE = v3.PURPLE
PURPLE_LIGHT = v3.PURPLE_LIGHT
GREY = v3.GREY
GREY_LIGHT = v3.GREY_LIGHT

COUNTRY_COLORS = v3.COUNTRY_COLORS
COUNTRY_MARKERS = v3.COUNTRY_MARKERS
COUNTRY_STYLES = v3.COUNTRY_STYLES
COUNTRY_NAMES = v3.COUNTRY_NAMES
ISO3_ORDER = v3.ISO3_ORDER


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def configure_style() -> None:
    v3.configure_style()
    mpl.rcParams.update(
        {
            "font.size": 7.0,
            "axes.labelsize": 7.2,
            "axes.titlesize": 8.1,
            "xtick.labelsize": 6.6,
            "ytick.labelsize": 6.6,
            "legend.fontsize": 6.6,
        }
    )


def export_v4(fig: plt.Figure, stem: str) -> list[Path]:
    outputs = v3.base.export(fig, stem)
    png = FIGURES / f"{stem}.png"
    reduced = FIGURES / f"{stem}_reduced_preview.png"
    journal = FIGURES / f"{stem}_journal_183mm_preview.png"
    with Image.open(png) as image:
        rgb = image.convert("RGB")
        compact = rgb.copy()
        compact.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        compact.save(reduced, dpi=(300, 300))

        target_width = round((183 / 25.4) * 300)
        target_height = round(rgb.height * target_width / rgb.width)
        printed = rgb.resize((target_width, target_height), Image.Resampling.LANCZOS)
        printed.save(journal, dpi=(300, 300))
    outputs.extend([reduced, journal])
    plt.close(fig)
    return outputs


def save_source(frame: pd.DataFrame, name: str) -> Path:
    path = SOURCE / name
    frame.to_csv(path, index=False)
    return path


def survey_frame(preflight: pd.DataFrame, matched: pd.DataFrame) -> pd.DataFrame:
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
    survey["label"] = survey.apply(
        lambda row: f"{row['country_name']} {int(row['survey_year'])}", axis=1
    )
    state_cols = [
        "adequate_count",
        "wash_only_gap_count",
        "energy_only_gap_count",
        "double_gap_count",
    ]
    survey["state_total"] = survey[state_cols].sum(axis=1)
    for column in state_cols:
        survey[f"{column}_share"] = survey[column] / survey["state_total"]
    return survey


def build_figure_2(preflight: pd.DataFrame, matched: pd.DataFrame) -> list[Path]:
    """Four formal panels: landscape, composition, and two trajectories."""
    survey = survey_frame(preflight, matched)
    state_cols = [
        "adequate_count",
        "wash_only_gap_count",
        "energy_only_gap_count",
        "double_gap_count",
    ]

    fig = plt.figure(figsize=(7.2, 6.70))
    grid = fig.add_gridspec(
        3,
        2,
        height_ratios=[1.55, 0.16, 0.82],
        width_ratios=[0.93, 1.07],
        hspace=0.22,
        wspace=0.33,
    )
    ax_a = fig.add_subplot(grid[0, 0])
    ax_b = fig.add_subplot(grid[0, 1])
    ax_key = fig.add_subplot(grid[1, :])
    ax_c = fig.add_subplot(grid[2, 0])
    ax_d = fig.add_subplot(grid[2, 1])

    heat_cols = [
        "strict_exposure_known_proportion",
        "weighted_double_gap_prevalence",
        "weighted_diarrhoea_prevalence",
        "weighted_strict_ari_prevalence",
    ]
    heat_labels = ["Strict\nknown", "Double\ngap", "Diarrhoea", "Strict\nARI"]
    heat = survey[heat_cols].to_numpy(dtype=float) * 100
    cmap = LinearSegmentedColormap.from_list(
        "publication_blue_v4", ["#F4F7F9", "#BFD9E9", BLUE]
    )
    norm = mpl.colors.Normalize(vmin=0, vmax=100)
    for row in range(heat.shape[0]):
        for column in range(heat.shape[1]):
            value = heat[row, column]
            fill = "#E5E8EA" if np.isnan(value) else cmap(norm(value))
            ax_a.add_patch(
                Rectangle(
                    (column - 0.5, row - 0.5),
                    1,
                    1,
                    facecolor=fill,
                    edgecolor="white",
                    linewidth=0.35,
                )
            )
            label = "NA" if np.isnan(value) else f"{value:.1f}"
            colour = MUTED if np.isnan(value) else ("white" if value >= 67 else INK)
            ax_a.text(
                column,
                row,
                label,
                ha="center",
                va="center",
                fontsize=6.6,
                color=colour,
            )
    ax_a.set_xlim(-0.5, len(heat_cols) - 0.5)
    ax_a.set_ylim(len(survey) - 0.5, -0.5)
    ax_a.set_xticks(range(len(heat_labels)), heat_labels)
    ax_a.set_yticks(range(len(survey)), survey["label"], fontsize=6.6)
    ax_a.tick_params(length=0)
    ax_a.set_title("Survey support and weighted morbidity (%)", loc="left", pad=7)
    v3.panel_label(ax_a, "a", x=-0.20)
    for spine in ax_a.spines.values():
        spine.set_visible(False)

    y = np.arange(len(survey))
    left = np.zeros(len(survey))
    state_specs = [
        ("adequate_count_share", "Adequate in both", GREY_LIGHT, GREY, ""),
        ("wash_only_gap_count_share", "WASH-only gap", BLUE_LIGHT, BLUE, "/"),
        ("energy_only_gap_count_share", "Energy-only gap", ORANGE_LIGHT, ORANGE, "\\"),
        ("double_gap_count_share", "Double gap", TEAL_LIGHT, TEAL, "."),
    ]
    for column, label, fill, edge, hatch in state_specs:
        values = survey[column].to_numpy() * 100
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
    ax_b.set_yticks([])
    ax_b.invert_yaxis()
    ax_b.set_xlim(0, 100)
    ax_b.set_title(
        "Four-state composition (%; unweighted records)", loc="left", pad=7
    )
    v3.panel_label(ax_b, "b", x=-0.12)
    ax_b.grid(axis="x", color=GRID, linewidth=0.4)
    ax_b.set_axisbelow(True)
    ax_b.spines["left"].set_visible(False)
    handles, labels = ax_b.get_legend_handles_labels()
    ax_key.axis("off")
    ax_key.legend(
        handles=handles,
        labels=labels,
        loc="center",
        ncol=4,
        frameon=False,
        columnspacing=1.2,
        handletextpad=0.4,
    )

    trajectory_specs = [
        (
            ax_c,
            "weighted_double_gap_prevalence",
            "Household double gap",
            "Double-gap prevalence (%)",
            (25, 102),
            "c",
        ),
        (
            ax_d,
            "weighted_diarrhoea_prevalence",
            "Caregiver-reported diarrhoea",
            "Weighted prevalence (%)",
            (4, 24),
            "d",
        ),
    ]
    for axis, column, title, ylabel, ylim, label in trajectory_specs:
        for iso3 in ISO3_ORDER:
            country = survey.loc[survey["country_iso3"].eq(iso3)].sort_values(
                "survey_year"
            )
            axis.plot(
                country["survey_year"],
                country[column] * 100,
                color=COUNTRY_COLORS[iso3],
                marker=COUNTRY_MARKERS[iso3],
                linestyle=COUNTRY_STYLES[iso3],
                linewidth=1.1,
                markersize=3.4,
            )
        axis.set_xlim(2000, 2020)
        axis.set_xticks([2000, 2005, 2010, 2015, 2020])
        axis.set_ylim(*ylim)
        axis.set_ylabel(ylabel)
        axis.set_xlabel("Survey year")
        axis.set_title(title, loc="left", pad=7)
        axis.grid(axis="both", color=GRID, linewidth=0.4)
        axis.set_axisbelow(True)
        v3.panel_label(axis, label, x=-0.15)
        v3.clean_axis(axis)

    fig.legend(
        handles=v3.country_handles(),
        loc="lower center",
        bbox_to_anchor=(0.5, 0.005),
        ncol=5,
        frameon=False,
        handlelength=2.0,
        columnspacing=1.0,
    )
    fig.subplots_adjust(left=0.16, right=0.985, top=0.965, bottom=0.105)

    save_source(survey, "figure_2_survey_landscape.csv")
    save_source(
        survey[
            [
                "survey_id",
                "country_iso3",
                "survey_year",
                *state_cols,
                *[f"{column}_share" for column in state_cols],
            ]
        ],
        "figure_2_state_composition.csv",
    )
    return export_v4(fig, "figure_2_survey_landscape")


def build_figure_3(
    estimates: pd.DataFrame,
    meta: pd.DataFrame,
    leave_survey: pd.DataFrame,
    leave_country: pd.DataFrame,
) -> list[Path]:
    """Hero forest with subordinate influence and prevalence evidence."""
    primary = (
        estimates.loc[
            estimates["model_id"].eq("primary_strict_v022")
            & estimates["status"].eq("PASS")
        ]
        .sort_values(["country_code", "survey_year"])
        .reset_index(drop=True)
    )
    pooled = meta.loc[
        meta["model_id"].eq("primary_strict_v022") & meta["method"].eq("REML")
    ].iloc[0]

    fig = plt.figure(figsize=(7.2, 7.70))
    outer = fig.add_gridspec(
        3,
        2,
        width_ratios=[1.38, 0.88],
        height_ratios=[1.10, 0.64, 0.62],
        wspace=0.47,
        hspace=0.66,
    )
    ax_a = fig.add_subplot(outer[:2, 0])
    ax_b = fig.add_subplot(outer[0, 1])
    ax_c = fig.add_subplot(outer[1, 1])
    bottom = outer[2, :].subgridspec(1, 5, wspace=0.28)
    axes_d = [fig.add_subplot(bottom[0, index]) for index in range(5)]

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
        labels.append(v3.survey_label(row.country_code, row.survey_year))
        y_values.append(current_y)
        current_y -= 1
        previous_country = row.country_code
    bands.append((group_top, current_y + 0.45))
    y = np.asarray(y_values)
    pooled_y = current_y - 0.45
    for index, (top, bottom_value) in enumerate(bands):
        if index % 2 == 1:
            ax_a.axhspan(bottom_value, top + 0.45, color=ROW_BAND, zorder=0)
    v3.base.forest_axis(
        ax_a,
        labels,
        primary["pr"].to_numpy(),
        primary["ci_low"].to_numpy(),
        primary["ci_high"].to_numpy(),
        y,
        xlim=(0.55, 2.4),
        xlabel="Adjusted prevalence ratio",
    )
    hero_ticks = [0.6, 0.8, 1.0, 1.5, 2.0]
    ax_a.set_xticks(hero_ticks)
    ax_a.set_xticklabels([f"{value:g}" for value in hero_ticks])
    ax_a.plot(
        [pooled["prediction_low"], pooled["prediction_high"]],
        [pooled_y, pooled_y],
        color=BLUE_LIGHT,
        linewidth=7.0,
        solid_capstyle="round",
        zorder=1,
    )
    ax_a.errorbar(
        pooled["pooled_pr"],
        pooled_y,
        xerr=[
            [pooled["pooled_pr"] - pooled["ci_low"]],
            [pooled["ci_high"] - pooled["pooled_pr"]],
        ],
        fmt="D",
        color=BLUE,
        ecolor=BLUE,
        elinewidth=1.4,
        capsize=2.5,
        markersize=5.2,
        zorder=4,
    )
    ax_a.axhline(pooled_y + 0.55, color=GRID, linewidth=0.7)
    ax_a.set_yticks(np.r_[y, pooled_y], labels + ["Pooled REML"])
    ax_a.get_yticklabels()[-1].set_fontweight("semibold")
    ax_a.set_ylim(pooled_y - 1.25, y.max() + 0.65)
    ax_a.set_title(
        "Primary evidence: survey estimates, pooled mean, and 95% PI",
        loc="left",
        pad=8,
    )
    v3.panel_label(ax_a, "a", x=-0.16)
    ax_a.text(
        0.01,
        pooled_y - 0.46,
        (
            f"PR {pooled['pooled_pr']:.3f} "
            f"(95% CI {pooled['ci_low']:.3f}–{pooled['ci_high']:.3f}); "
            f"95% PI {pooled['prediction_low']:.3f}–{pooled['prediction_high']:.3f}; "
            f"I² {pooled['i2']:.1f}%"
        ),
        transform=ax_a.get_yaxis_transform(),
        fontsize=6.6,
        color=MUTED,
        va="top",
    )

    leave_survey_plot = leave_survey.copy()
    leave_survey_plot["survey_id"] = leave_survey_plot["model_id"].str.replace(
        "leave_out_", "", regex=False
    )
    leave_survey_plot = leave_survey_plot.merge(
        primary[["survey_id", "country_code", "survey_year"]],
        on="survey_id",
        how="left",
        validate="one_to_one",
    ).sort_values(["country_code", "survey_year"])
    v3.forest_points(
        ax_b,
        [
            f"− {v3.survey_label(row.country_code, row.survey_year)}"
            for row in leave_survey_plot.itertuples()
        ],
        leave_survey_plot["pooled_pr"].to_numpy(),
        leave_survey_plot["ci_low"].to_numpy(),
        leave_survey_plot["ci_high"].to_numpy(),
        primary_reference=float(pooled["pooled_pr"]),
        xlim=(1.0, 1.28),
        xlabel="Pooled PR after exclusion",
    )
    ax_b.set_title("Leave-one-survey-out", loc="left", pad=7)
    v3.panel_label(ax_b, "b", x=-0.24)

    leave_country_plot = leave_country.copy()
    leave_country_plot["country_code"] = leave_country_plot["model_id"].str.replace(
        "leave_out_country_", "", regex=False
    )
    leave_country_plot["country_name"] = leave_country_plot["country_code"].map(
        v3.CODE_TO_NAME
    )
    leave_country_plot = leave_country_plot.sort_values("country_name")
    v3.forest_points(
        ax_c,
        [f"− {name}" for name in leave_country_plot["country_name"]],
        leave_country_plot["pooled_pr"].to_numpy(),
        leave_country_plot["ci_low"].to_numpy(),
        leave_country_plot["ci_high"].to_numpy(),
        primary_reference=float(pooled["pooled_pr"]),
        xlim=(1.0, 1.26),
        xlabel="Pooled PR after exclusion",
    )
    ax_c.set_title("Leave-one-country-out", loc="left", pad=7)
    v3.panel_label(ax_c, "c", x=-0.20)

    for index, code in enumerate(["KE", "LB", "NI", "NP", "ZM"]):
        country = primary.loc[primary["country_code"].eq(code)].sort_values(
            "survey_year"
        )
        axis = axes_d[index]
        axis.plot(
            country["survey_year"],
            country["weighted_prev_0"] * 100,
            color=GREY,
            marker="o",
            linewidth=1.0,
            markersize=3.0,
        )
        axis.plot(
            country["survey_year"],
            country["weighted_prev_1"] * 100,
            color=TEAL,
            marker="D",
            linewidth=1.0,
            markersize=3.0,
        )
        axis.set_title(v3.CODE_TO_NAME[code], fontsize=6.6, pad=4)
        axis.set_ylim(5, 24)
        axis.set_xticks(country["survey_year"])
        axis.tick_params(axis="x", labelrotation=45, labelsize=6.6)
        axis.grid(axis="y", color=GRID, linewidth=0.38)
        axis.set_axisbelow(True)
        if index == 0:
            axis.set_ylabel("Weighted diarrhoea (%)")
            v3.panel_label(axis, "d", x=-0.42, y=1.03)
        else:
            axis.set_yticklabels([])
        v3.clean_axis(axis)
    axes_d[0].text(
        0,
        1.14,
        "Exposure-group prevalence profiles",
        transform=axes_d[0].transAxes,
        fontsize=7.5,
        fontweight="semibold",
        va="bottom",
    )
    axes_d[2].legend(
        handles=[
            Line2D(
                [0],
                [0],
                color=GREY,
                marker="o",
                linewidth=1,
                markersize=3,
                label="Non-double",
            ),
            Line2D(
                [0],
                [0],
                color=TEAL,
                marker="D",
                linewidth=1,
                markersize=3,
                label="Double gap",
            ),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 1.22),
        ncol=2,
        frameon=False,
        columnspacing=0.8,
        handletextpad=0.4,
    )

    fig.subplots_adjust(left=0.17, right=0.985, bottom=0.055, top=0.970)
    save_source(primary, "figure_3_primary_survey_estimates.csv")
    save_source(leave_survey_plot, "figure_3_leave_one_survey_out.csv")
    save_source(leave_country_plot, "figure_3_leave_one_country_out.csv")
    save_source(pd.DataFrame([pooled]), "figure_3_primary_meta_summary.csv")
    return export_v4(fig, "figure_3_primary_association")


def build_figure_5(
    matched: pd.DataFrame,
    intervals: pd.DataFrame,
) -> list[Path]:
    """Four formal panels with detailed country profiles delegated to Extended Data."""
    fig = plt.figure(figsize=(7.2, 5.90))
    grid = fig.add_gridspec(
        2,
        2,
        width_ratios=[1.03, 0.97],
        height_ratios=[1.0, 1.03],
        hspace=0.62,
        wspace=0.42,
    )
    ax_a = fig.add_subplot(grid[0, 0])
    ax_b = fig.add_subplot(grid[0, 1])
    ax_c = fig.add_subplot(grid[1, 0])
    ax_d = fig.add_subplot(grid[1, 1])

    correlations: list[dict[str, object]] = []
    specifications = [
        {
            "axis": ax_a,
            "x": "national_dual_service_gap",
            "y": "weighted_double_gap_prevalence",
            "xlabel": "National dual-service gap (%)",
            "ylabel": "Household double gap (proportion)",
            "title": "Infrastructure concordance",
            "panel": "a",
            "xlog": False,
        },
        {
            "axis": ax_b,
            "x": "diarrhoeal_death_rate_per_100k",
            "y": "weighted_diarrhoea_prevalence",
            "xlabel": "Diarrhoeal death rate per 100,000",
            "ylabel": "Reported diarrhoea (proportion)",
            "title": "Diarrhoea–mortality concordance",
            "panel": "b",
            "xlog": True,
        },
    ]
    for specification in specifications:
        axis = specification.pop("axis")
        rho, n_value = v3.scatter_trajectory(axis, matched, **specification)
        correlations.append(
            {
                "comparison": specification["title"],
                "rho": rho,
                "n": n_value,
            }
        )
    ax_b.set_xticks([50, 100, 200, 400])
    ax_b.set_xticklabels(["50", "100", "200", "400"])
    ax_b.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    ax_b.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())

    for title, x, y in [
        (
            "ARI–LRI concordance",
            "lri_death_rate_per_100k",
            "weighted_strict_ari_prevalence",
        ),
        (
            "Association–mortality concordance",
            "diarrhoeal_death_rate_per_100k",
            "primary_log_pr",
        ),
    ]:
        rho, n_value = v3.base.spearman_rho(matched, x, y)
        correlations.append({"comparison": title, "rho": rho, "n": n_value})

    correlation = pd.DataFrame(correlations)
    y_c = np.arange(len(correlation))[::-1]
    ax_c.axvline(0, color="#AAB3BA", linewidth=0.7)
    labels = [
        "Infrastructure",
        "Diarrhoea–mortality",
        "ARI–LRI",
        "PR–mortality",
    ]
    for y_value, row in zip(y_c, correlation.itertuples()):
        colour = TEAL if row.rho > 0.5 else GREY
        ax_c.hlines(y_value, 0, row.rho, color=colour, linewidth=2.0)
        ax_c.scatter(
            row.rho,
            y_value,
            s=28,
            color=TEAL if row.rho > 0.5 else INK,
            zorder=3,
        )
        ax_c.text(
            0.98,
            y_value,
            f"ρ={row.rho:.3f} · n={row.n}",
            transform=ax_c.get_yaxis_transform(),
            ha="right",
            va="center",
            fontsize=6.6,
            color=TEAL if row.rho > 0.5 else MUTED,
            fontweight="semibold" if row.rho > 0.5 else "normal",
        )
    ax_c.set_xlim(-0.25, 1.0)
    ax_c.set_yticks(y_c, labels, fontsize=6.6)
    ax_c.tick_params(axis="y", length=0)
    ax_c.set_xlabel("Spearman rank correlation")
    ax_c.set_title("Four descriptive cross-scale checks", loc="left", pad=8)
    v3.panel_label(ax_c, "c", x=-0.18)
    ax_c.spines["left"].set_visible(False)

    interval_labels = [
        f"{row.country_iso3} {int(row.start_year)}–{int(row.end_year)}"
        for row in intervals.itertuples()
    ]
    ax_d.set_xlim(-0.45, 1.45)
    ax_d.set_ylim(len(intervals) - 0.35, -0.65)
    for row_index in range(len(intervals)):
        if row_index % 2 == 1:
            ax_d.axhspan(
                row_index - 0.5,
                row_index + 0.5,
                color=ROW_BAND,
                zorder=0,
            )
    for row_index, row in intervals.reset_index(drop=True).iterrows():
        for column_index, column in enumerate(
            ["infrastructure_direction", "outcome_direction"]
        ):
            status = row[column]
            if status == "aligned":
                fill, edge, text_colour, label = TEAL_LIGHT, TEAL, TEAL, "A"
            elif status == "mismatched":
                fill, edge, text_colour, label = (
                    ORANGE_LIGHT,
                    ORANGE,
                    "#93420F",
                    "M",
                )
            else:
                fill, edge, text_colour, label = GREY_LIGHT, GREY, MUTED, "—"
            chip = FancyBboxPatch(
                (column_index - 0.17, row_index - 0.26),
                0.34,
                0.52,
                boxstyle="round,pad=0.02,rounding_size=0.07",
                facecolor=fill,
                edgecolor=edge,
                linewidth=0.75,
            )
            ax_d.add_patch(chip)
            ax_d.text(
                column_index,
                row_index,
                label,
                ha="center",
                va="center",
                fontsize=6.6,
                color=text_colour,
                fontweight="bold",
            )
    ax_d.set_xticks([0, 1], ["Infrastructure", "Outcome"])
    ax_d.set_yticks(np.arange(len(intervals)), interval_labels)
    ax_d.tick_params(
        axis="x", top=True, labeltop=True, bottom=False, labelbottom=False
    )
    ax_d.tick_params(axis="y", length=0, pad=3, labelsize=6.6)
    for spine in ax_d.spines.values():
        spine.set_visible(False)
    aligned_infra = int(intervals["infrastructure_direction"].eq("aligned").sum())
    aligned_outcome = int(intervals["outcome_direction"].eq("aligned").sum())
    ax_d.set_title(
        (
            "Direction concordance across intervals\n"
            f"Infrastructure {aligned_infra}/11 · outcome {aligned_outcome}/11 aligned"
        ),
        loc="left",
        pad=8,
        fontsize=7.2,
        linespacing=1.30,
    )
    v3.panel_label(ax_d, "d", x=-0.20)
    ax_d.legend(
        handles=[
            Patch(facecolor=TEAL_LIGHT, edgecolor=TEAL, label="A aligned"),
            Patch(facecolor=ORANGE_LIGHT, edgecolor=ORANGE, label="M mismatched"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, -0.18),
        ncol=2,
        frameon=False,
    )

    fig.legend(
        handles=v3.country_handles(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.995),
        ncol=5,
        frameon=False,
        handlelength=2.0,
        columnspacing=1.0,
    )
    fig.subplots_adjust(left=0.13, right=0.985, bottom=0.095, top=0.885)
    save_source(matched, "figure_5_cross_scale_matched_summaries.csv")
    save_source(correlation, "figure_5_cross_scale_correlations.csv")
    save_source(intervals, "figure_5_interval_concordance.csv")
    return export_v4(fig, "figure_5_cross_scale_concordance")


def build_contract() -> dict[str, object]:
    return {
        "version": "publication_v4",
        "backend": "Python/matplotlib only",
        "new_inferential_analysis": False,
        "target": {
            "main_figures": 5,
            "extended_data_figures": 1,
            "final_width_mm": 183,
            "minimum_text_pt": 6.5,
            "exports": [
                "SVG with editable text",
                "vector PDF",
                "600 dpi PNG",
                "600 dpi LZW TIFF",
                "reduced-size preview",
                "183 mm journal preview at 300 dpi",
                "grayscale preview",
                "deuteranopia preview",
                "protanopia preview",
            ],
        },
        "figures": {
            "figure_1": {
                "title": "Study architecture, survey coverage, exposure definition, and evidence boundary",
                "archetype": "schematic-led composite",
                "core_conclusion": "The study links household surveys to national indicators through disclosure-safe summaries while retaining prespecified gates and a noncausal boundary.",
                "formal_panels": 6,
                "atomic_views": 13,
                "panel_map": {
                    "a": "data scales and disclosure-safe linkage",
                    "b": "country survey timelines",
                    "c": "participant and survey flow",
                    "d": "four exposure components",
                    "e": "four-state matrix",
                    "f": "evidence chain and interpretation boundary",
                },
                "reviewer_risk": "Coverage must not imply global representativeness or reveal restricted locations.",
            },
            "figure_2": {
                "title": "Survey landscape and within-country trajectories",
                "archetype": "asymmetric quantitative grid",
                "core_conclusion": "Survey support, exposure composition, and morbidity varied across settings, while household double gaps generally declined over time.",
                "formal_panels": 4,
                "atomic_views": 4,
                "panel_map": {
                    "a": "survey-by-metric heatmap",
                    "b": "unweighted four-state record composition",
                    "c": "multi-country double-gap trajectories",
                    "d": "multi-country diarrhoea trajectories",
                },
                "reviewer_risk": "Four-state composition is unweighted record composition, not population prevalence.",
            },
            "figure_3": {
                "title": "Primary association, transportability, and influence",
                "archetype": "asymmetric mixed-modality quantitative figure",
                "core_conclusion": "The pooled mean association is modest, its prediction interval includes one, and no survey or country determines its direction.",
                "formal_panels": 4,
                "atomic_views": 9,
                "panel_map": {
                    "a": "hero forest with pooled confidence and prediction intervals",
                    "b": "leave-one-survey-out influence",
                    "c": "leave-one-country-out influence",
                    "d": "five country prevalence profiles",
                },
                "reviewer_risk": "The prediction interval is survey-level and every estimate is associational.",
            },
            "figure_4": {
                "title": "Robustness, classification extremes, diagnostic outcomes, and secondary contrasts",
                "archetype": "quantitative grid",
                "core_conclusion": "Prespecified alternatives are stable, whereas null diagnostics and multiplicity-adjusted secondary results constrain interpretation.",
                "formal_panels": 6,
                "atomic_views": 12,
                "panel_map": {
                    "a": "prespecified robustness forest",
                    "b": "unknown-classification extremes",
                    "c": "strict ARI and child-sex diagnostics",
                    "d": "four-state contrasts",
                    "e": "subgroup and interaction evidence",
                    "f": "raw and adjusted p-value matrix without pass-fail labels",
                },
                "reviewer_risk": "Robustness and null controls do not establish exchangeability or causality.",
            },
            "figure_5": {
                "title": "Descriptive cross-scale concordance and mismatch",
                "archetype": "asymmetric quantitative grid",
                "core_conclusion": "Infrastructure concordance is stronger than health concordance, and outcome directions mismatch in four of 11 intervals.",
                "formal_panels": 4,
                "atomic_views": 4,
                "panel_map": {
                    "a": "household versus national infrastructure gap",
                    "b": "household diarrhoea versus national mortality",
                    "c": "four descriptive correlations",
                    "d": "interval direction concordance",
                },
                "reviewer_risk": "Repeated observations are non-independent and do not provide validation, causal effects, or country scores.",
            },
            "extended_data_figure_1": {
                "title": "Country-specific infrastructure and morbidity–mortality profiles",
                "archetype": "quantitative grid",
                "core_conclusion": "Country profiles support targeted follow-up rather than performance ranking.",
                "formal_panels": 10,
                "atomic_views": 10,
                "panel_map": {
                    "a-e": "country infrastructure profiles",
                    "f-j": "country diarrhoea-mortality profiles",
                },
                "reviewer_risk": "Countries remain alphabetical and unranked.",
            },
        },
        "global_interpretation_boundary": [
            "All primary estimates are associations.",
            "Cross-scale analyses are descriptive and non-independent.",
            "No panel estimates intervention effects, attributable burden, prevented deaths, biological synergy, or country performance.",
            "Restricted DHS microdata and cluster coordinates are never exported.",
        ],
    }


def main() -> None:
    configure_style()
    FIGURES.mkdir(parents=True, exist_ok=True)
    SOURCE.mkdir(parents=True, exist_ok=True)

    v3.OUTPUT = OUTPUT
    v3.FIGURES = FIGURES
    v3.SOURCE = SOURCE
    v3.base.OUTPUT = OUTPUT
    v3.base.FIGURES = FIGURES
    v3.base.SOURCE = SOURCE
    v3.export_v3 = export_v4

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
    outputs.extend(v3.build_figure_1(preflight, matched))
    outputs.extend(build_figure_2(preflight, matched))
    outputs.extend(build_figure_3(estimates, meta, leave_survey, leave_country))
    outputs.extend(v3.build_figure_4(meta, bounds, secondary, journal_clean=True))
    outputs.extend(build_figure_5(matched, intervals))
    outputs.extend(v3.build_extended_data_figure_1(matched))

    contract = build_contract()
    panel_inventory = {
        key: {
            "formal_panels": int(value["formal_panels"]),
            "atomic_views": int(value["atomic_views"]),
        }
        for key, value in contract["figures"].items()
    }
    (OUTPUT / "figure_contract.json").write_text(
        json.dumps(contract, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (OUTPUT / "panel_inventory.json").write_text(
        json.dumps(panel_inventory, indent=2) + "\n",
        encoding="utf-8",
    )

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
    (OUTPUT / "figure_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"PASS_PUBLICATION_V4 built {len(figure_files)} figure files and "
        f"{len(source_files)} source-data files in {OUTPUT}"
    )


if __name__ == "__main__":
    main()
