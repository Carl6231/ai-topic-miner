#!/usr/bin/env python3
"""Build disclosure-safe publication tables and figures for the DHS study."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch


RESULTS = Path("reports/dhs_cross_scale/results")
CROSS = Path("reports/dhs_cross_scale/cross_scale")
OUTPUT = Path("reports/dhs_cross_scale/publication")
FIGURES = OUTPUT / "figures"
TABLES = OUTPUT / "tables"

OKABE_ITO = {
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "black": "#24313A",
    "gray": "#7B8794",
}

INK = "#24313A"
MUTED = "#68757F"
GRID = "#DCE2E6"
ROW_BAND = "#F6F8F9"
PRIMARY = OKABE_ITO["blue"]
ALIGNED_FILL = "#DCEFE9"
ALIGNED_EDGE = "#3C8874"
ALIGNED_TEXT = "#216B5A"
MISMATCH_FILL = "#FBE8D9"
MISMATCH_EDGE = OKABE_ITO["vermillion"]
MISMATCH_TEXT = "#A34700"
MIXED_FILL = "#ECEFF1"
MIXED_EDGE = "#98A2AA"
MIXED_TEXT = "#59636B"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "font.size": 7.5,
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.edgecolor": INK,
            "axes.labelsize": 8,
            "axes.titlesize": 9,
            "axes.titleweight": "semibold",
            "xtick.color": INK,
            "ytick.color": INK,
            "xtick.labelsize": 6.8,
            "ytick.labelsize": 6.8,
            "legend.fontsize": 6.8,
            "axes.linewidth": 0.75,
            "xtick.major.width": 0.75,
            "ytick.major.width": 0.75,
            "xtick.major.size": 3,
            "ytick.major.size": 3,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.03,
            "savefig.facecolor": "white",
        }
    )


def color_vision_preview(image: Image.Image, matrix: tuple[float, ...]) -> Image.Image:
    return image.convert("RGB").convert("RGB", matrix)


def export(fig: plt.Figure, stem: str) -> list[Path]:
    outputs = [FIGURES / f"{stem}.pdf", FIGURES / f"{stem}.png"]
    fig.savefig(outputs[0], facecolor="white")
    fig.savefig(outputs[1], dpi=600, facecolor="white")
    grayscale = FIGURES / f"{stem}_grayscale_preview.png"
    deuteranopia = FIGURES / f"{stem}_deuteranopia_preview.png"
    protanopia = FIGURES / f"{stem}_protanopia_preview.png"
    with Image.open(outputs[1]) as image:
        image.convert("L").save(grayscale, dpi=(300, 300))
        color_vision_preview(
            image,
            (
                0.625,
                0.375,
                0.0,
                0.0,
                0.700,
                0.300,
                0.0,
                0.0,
                0.000,
                0.300,
                0.700,
                0.0,
            ),
        ).save(deuteranopia, dpi=(300, 300))
        color_vision_preview(
            image,
            (
                0.567,
                0.433,
                0.0,
                0.0,
                0.558,
                0.442,
                0.0,
                0.0,
                0.000,
                0.242,
                0.758,
                0.0,
            ),
        ).save(protanopia, dpi=(300, 300))
    outputs.extend([grayscale, deuteranopia, protanopia])
    return outputs


def build_forest_figure(
    estimates: pd.DataFrame,
    meta: pd.DataFrame,
) -> list[Path]:
    primary = estimates.loc[
        estimates["model_id"].eq("primary_strict_v022")
        & estimates["status"].eq("PASS")
    ].sort_values(["country_code", "survey_year"])
    pooled = meta.loc[
        meta["model_id"].eq("primary_strict_v022")
        & meta["method"].eq("REML")
    ].iloc[0]
    sensitivity_order = [
        ("primary_strict_v022", "Primary: strict, v022"),
        ("broad_water_v022", "Broad water coding"),
        ("wealth_replacement_v022", "DHS wealth replacement"),
        ("no_ses_v022", "No socioeconomic score"),
        ("primary_strict_v023", "Alternate v023 strata"),
        ("residence_urban_v022", "Urban subgroup"),
        ("residence_rural_v022", "Rural subgroup"),
    ]
    sensitivity = (
        meta.set_index("model_id")
        .loc[[item[0] for item in sensitivity_order]]
        .reset_index()
    )
    sensitivity["label"] = [item[1] for item in sensitivity_order]

    country_names = {
        "KE": "Kenya",
        "LB": "Liberia",
        "NI": "Niger",
        "NP": "Nepal",
        "ZM": "Zambia",
    }
    country_order = list(primary["country_code"].drop_duplicates())
    group_gap = 0.55
    current_y = len(primary) + group_gap * (len(country_order) - 1)
    y_positions: list[float] = []
    labels: list[str] = []
    group_spans: list[tuple[float, float]] = []
    for group_index, country_code in enumerate(country_order):
        rows = primary.loc[primary["country_code"].eq(country_code)]
        group_top = current_y
        for row in rows.itertuples():
            y_positions.append(current_y)
            labels.append(f"{country_names[country_code]}  {int(row.survey_year)}")
            current_y -= 1
        group_bottom = current_y + 1
        group_spans.append((group_bottom - 0.42, group_top + 0.42))
        if group_index < len(country_order) - 1:
            current_y -= group_gap
    y = np.asarray(y_positions)
    pooled_y = current_y - 0.85

    fig = plt.figure(figsize=(7.2, 5.25))
    outer = fig.add_gridspec(
        1,
        2,
        width_ratios=[1.55, 1.0],
        wspace=0.43,
    )
    grid_a = outer[0].subgridspec(1, 2, width_ratios=[1.0, 0.57], wspace=0.025)
    grid_b = outer[1].subgridspec(1, 2, width_ratios=[1.0, 0.58], wspace=0.025)
    ax_a = fig.add_subplot(grid_a[0])
    ax_a_values = fig.add_subplot(grid_a[1], sharey=ax_a)
    ax_b = fig.add_subplot(grid_b[0])
    ax_b_values = fig.add_subplot(grid_b[1], sharey=ax_b)

    for group_index, (bottom, top) in enumerate(group_spans):
        if group_index % 2 == 1:
            ax_a.axhspan(bottom, top, color=ROW_BAND, zorder=0)

    ax_a.errorbar(
        primary["pr"],
        y,
        xerr=[
            primary["pr"] - primary["ci_low"],
            primary["ci_high"] - primary["pr"],
        ],
        fmt="o",
        color=INK,
        ecolor=OKABE_ITO["gray"],
        elinewidth=0.85,
        capsize=1.8,
        capthick=0.85,
        markersize=3.3,
        zorder=3,
    )
    ax_a.axhline(pooled_y + 0.55, color=GRID, linewidth=0.7, zorder=1)
    ax_a.errorbar(
        pooled["pooled_pr"],
        pooled_y,
        xerr=[
            [pooled["pooled_pr"] - pooled["ci_low"]],
            [pooled["ci_high"] - pooled["pooled_pr"]],
        ],
        fmt="D",
        color=PRIMARY,
        ecolor=PRIMARY,
        elinewidth=1.35,
        capsize=2.5,
        capthick=1.2,
        markersize=5.2,
        zorder=4,
    )
    ax_a.axvline(1, color="#AAB3BA", linestyle=(0, (3, 2)), linewidth=0.75)
    ax_a.set_xscale("log")
    ax_a.set_xlim(0.55, 2.4)
    ax_a.xaxis.set_major_locator(
        mpl.ticker.FixedLocator([0.6, 0.8, 1.0, 1.5, 2.0])
    )
    ax_a.xaxis.set_major_formatter(
        mpl.ticker.FixedFormatter(["0.6", "0.8", "1.0", "1.5", "2.0"])
    )
    ax_a.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    ax_a.set_yticks(np.r_[y, pooled_y], labels + ["Pooled REML"])
    ax_a.set_ylim(pooled_y - 0.75, y.max() + 0.7)
    ax_a.set_xlabel("Adjusted prevalence ratio")
    ax_a.set_title("A   Survey-round estimates", loc="left", pad=11)
    ax_a.tick_params(axis="y", length=0, pad=5)
    ax_a.get_yticklabels()[-1].set_fontweight("semibold")
    ax_a.text(
        0.0,
        pooled_y - 0.43,
        f"k = {int(pooled['k'])}; I² = {pooled['i2']:.1f}%",
        transform=ax_a.get_yaxis_transform(),
        fontsize=6.4,
        color=MUTED,
        va="top",
        ha="left",
    )

    ax_a_values.set_xlim(0, 1)
    ax_a_values.set_ylim(ax_a.get_ylim())
    ax_a_values.axis("off")
    ax_a_values.set_title("Adjusted PR (95% CI)", loc="left", fontsize=7.1, pad=11)
    for row, y_value in zip(primary.itertuples(), y):
        ax_a_values.text(
            0,
            y_value,
            f"{row.pr:.3f} ({row.ci_low:.3f}–{row.ci_high:.3f})",
            va="center",
            ha="left",
            fontsize=6.3,
            color=INK,
        )
    ax_a_values.text(
        0,
        pooled_y,
        f"{pooled['pooled_pr']:.3f} ({pooled['ci_low']:.3f}–{pooled['ci_high']:.3f})",
        va="center",
        ha="left",
        fontsize=6.4,
        color=PRIMARY,
        fontweight="semibold",
    )

    y2 = np.asarray([8.5, 7.0, 6.0, 5.0, 4.0, 2.6, 1.6])
    for row_index, row in sensitivity.iterrows():
        is_primary = row_index == 0
        color = PRIMARY if is_primary else INK
        ax_b.errorbar(
            row["pooled_pr"],
            y2[row_index],
            xerr=[
                [row["pooled_pr"] - row["ci_low"]],
                [row["ci_high"] - row["pooled_pr"]],
            ],
            fmt="D" if is_primary else "o",
            color=color,
            ecolor=color if is_primary else OKABE_ITO["gray"],
            elinewidth=1.2 if is_primary else 0.85,
            capsize=2.2 if is_primary else 1.8,
            capthick=1.0 if is_primary else 0.8,
            markersize=4.8 if is_primary else 3.5,
            zorder=3,
        )
    ax_b.axhline(7.75, color=GRID, linewidth=0.7)
    ax_b.axhline(3.3, color=GRID, linewidth=0.7)
    ax_b.axvline(1, color="#AAB3BA", linestyle=(0, (3, 2)), linewidth=0.75)
    ax_b.set_xscale("log")
    ax_b.set_xlim(0.8, 1.5)
    ax_b.xaxis.set_major_locator(
        mpl.ticker.FixedLocator([0.8, 1.0, 1.2, 1.5])
    )
    ax_b.xaxis.set_major_formatter(
        mpl.ticker.FixedFormatter(["0.8", "1.0", "1.2", "1.5"])
    )
    ax_b.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    ax_b.set_yticks(y2, sensitivity["label"])
    ax_b.set_ylim(0.8, 9.2)
    ax_b.set_xlabel("Pooled prevalence ratio")
    ax_b.set_title("B   Sensitivity analyses", loc="left", pad=11)
    ax_b.tick_params(axis="y", length=0, pad=5, labelsize=6.3)
    ax_b.get_yticklabels()[0].set_fontweight("semibold")

    ax_b_values.set_xlim(0, 1)
    ax_b_values.set_ylim(ax_b.get_ylim())
    ax_b_values.axis("off")
    for row_index, row in sensitivity.iterrows():
        ax_b_values.text(
            0,
            y2[row_index],
            f"{row['pooled_pr']:.3f}\n({row['ci_low']:.3f}–{row['ci_high']:.3f})",
            va="center",
            ha="left",
            fontsize=6.1,
            color=PRIMARY if row_index == 0 else INK,
            fontweight="semibold" if row_index == 0 else "normal",
            linespacing=1.0,
        )

    fig.subplots_adjust(left=0.145, right=0.985, bottom=0.115, top=0.925)
    outputs = export(fig, "figure_1_forest_and_sensitivity")
    plt.close(fig)
    return outputs


def build_cross_scale_figure(
    matched: pd.DataFrame,
    intervals: pd.DataFrame,
) -> list[Path]:
    country_colors = {
        "KEN": OKABE_ITO["blue"],
        "LBR": OKABE_ITO["orange"],
        "NER": OKABE_ITO["green"],
        "NPL": OKABE_ITO["purple"],
        "ZMB": OKABE_ITO["vermillion"],
    }
    country_styles = {
        "KEN": {"marker": "o", "linestyle": "-"},
        "LBR": {"marker": "s", "linestyle": "--"},
        "NER": {"marker": "^", "linestyle": "-."},
        "NPL": {"marker": "D", "linestyle": ":"},
        "ZMB": {"marker": "P", "linestyle": (0, (3, 1, 1, 1))},
    }
    country_names = {
        "KEN": "Kenya",
        "LBR": "Liberia",
        "NER": "Niger",
        "NPL": "Nepal",
        "ZMB": "Zambia",
    }
    fig = plt.figure(figsize=(7.2, 6.45))
    grid = fig.add_gridspec(
        2,
        2,
        height_ratios=[1.08, 1.0],
        hspace=0.55,
        wspace=0.36,
    )
    ax1 = fig.add_subplot(grid[0, 0])
    ax2 = fig.add_subplot(grid[0, 1])
    ax3 = fig.add_subplot(grid[1, :])
    label_offsets = {
        "infrastructure": {
            ("KEN", "first"): (4, 4),
            ("KEN", "last"): (-7, 7),
            ("LBR", "first"): (5, 7),
            ("LBR", "last"): (4, -15),
            ("NER", "first"): (8, -18),
            ("NER", "last"): (6, 8),
            ("NPL", "first"): (4, 4),
            ("NPL", "last"): (4, 4),
            ("ZMB", "first"): (8, 9),
            ("ZMB", "last"): (8, -19),
        },
        "outcome": {
            ("KEN", "first"): (4, 4),
            ("KEN", "last"): (4, 4),
            ("LBR", "first"): (4, 4),
            ("LBR", "last"): (4, 4),
            ("NER", "first"): (4, 4),
            ("NER", "last"): (4, 4),
            ("NPL", "first"): (4, 4),
            ("NPL", "last"): (4, -12),
            ("ZMB", "first"): (4, -12),
            ("ZMB", "last"): (4, 4),
        },
    }

    for country_iso3, country in matched.groupby("country_iso3", sort=True):
        country = country.sort_values("survey_year")
        color = country_colors[country_iso3]
        style = country_styles[country_iso3]
        ax1.plot(
            country["national_dual_service_gap"],
            country["weighted_double_gap_prevalence"] * 100,
            marker=style["marker"],
            linestyle=style["linestyle"],
            linewidth=1.1,
            markersize=4.2,
            color=color,
            alpha=0.92,
            label=country_names[country_iso3],
        )
        ax2.plot(
            country["diarrhoeal_death_rate_per_100k"],
            country["weighted_diarrhoea_prevalence"] * 100,
            marker=style["marker"],
            linestyle=style["linestyle"],
            linewidth=1.1,
            markersize=4.2,
            color=color,
            alpha=0.92,
            label=country_names[country_iso3],
        )
        endpoints = [
            ("first", country.iloc[0]),
            ("last", country.iloc[-1]),
        ]
        for endpoint, row in endpoints:
            year = int(row.survey_year)
            ax1.annotate(
                str(year),
                (
                    row.national_dual_service_gap,
                    row.weighted_double_gap_prevalence * 100,
                ),
                xytext=label_offsets["infrastructure"][(country_iso3, endpoint)],
                textcoords="offset points",
                fontsize=5.4,
                color=color,
                fontweight="semibold",
                ha=(
                    "right"
                    if label_offsets["infrastructure"][
                        (country_iso3, endpoint)
                    ][0]
                    < 0
                    else "left"
                ),
                bbox={
                    "facecolor": "white",
                    "edgecolor": "none",
                    "alpha": 0.72,
                    "pad": 0.25,
                },
                clip_on=False,
            )
            ax2.annotate(
                str(year),
                (
                    row.diarrhoeal_death_rate_per_100k,
                    row.weighted_diarrhoea_prevalence * 100,
                ),
                xytext=label_offsets["outcome"][(country_iso3, endpoint)],
                textcoords="offset points",
                fontsize=5.4,
                color=color,
                fontweight="semibold",
                ha=(
                    "right"
                    if label_offsets["outcome"][(country_iso3, endpoint)][0] < 0
                    else "left"
                ),
                bbox={
                    "facecolor": "white",
                    "edgecolor": "none",
                    "alpha": 0.72,
                    "pad": 0.25,
                },
                clip_on=False,
            )

    ax1.set_xlabel("National dual-service gap (%)")
    ax1.set_ylabel("Household double-gap prevalence (%)")
    ax1.set_title("A   Infrastructure trajectories", loc="left", pad=9)
    ax2.set_xscale("log")
    ax2.set_xlabel("Under-five diarrhoeal death rate\n(per 100,000)")
    ax2.set_ylabel("Reported diarrhoea prevalence (%)")
    ax2.set_title("B   Outcome trajectories", loc="left", pad=9)
    for axis in (ax1, ax2):
        axis.grid(
            which="major",
            axis="both",
            color=GRID,
            linewidth=0.45,
            alpha=0.75,
        )
        axis.set_axisbelow(True)

    legend_handles = [
        Line2D(
            [0],
            [0],
            color=country_colors[country],
            marker=country_styles[country]["marker"],
            linestyle=country_styles[country]["linestyle"],
            linewidth=1.1,
            markersize=4.2,
            label=country_names[country],
        )
        for country in country_colors
    ]
    fig.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.985),
        ncol=5,
        frameon=False,
        handlelength=2.2,
        columnspacing=1.35,
    )

    interval_labels = [
        f"{row.country_iso3} {int(row.start_year)}–{int(row.end_year)}"
        for row in intervals.itertuples()
    ]
    direction_columns = [
        "infrastructure_direction",
        "outcome_direction",
    ]
    ax3.set_xlim(-0.55, 1.55)
    ax3.set_ylim(len(intervals) - 0.35, -0.65)
    for row_index in range(len(intervals)):
        if row_index % 2 == 1:
            ax3.axhspan(
                row_index - 0.5,
                row_index + 0.5,
                color=ROW_BAND,
                zorder=0,
            )
    for row_index, row in intervals.reset_index(drop=True).iterrows():
        for column_index, column in enumerate(direction_columns):
            status = row[column]
            if status == "aligned":
                fill, edge, text_color, label = (
                    ALIGNED_FILL,
                    ALIGNED_EDGE,
                    ALIGNED_TEXT,
                    "A",
                )
            elif status == "mismatched":
                fill, edge, text_color, label = (
                    MISMATCH_FILL,
                    MISMATCH_EDGE,
                    MISMATCH_TEXT,
                    "M",
                )
            else:
                fill, edge, text_color, label = (
                    MIXED_FILL,
                    MIXED_EDGE,
                    MIXED_TEXT,
                    "—",
                )
            chip = FancyBboxPatch(
                (column_index - 0.17, row_index - 0.27),
                0.34,
                0.54,
                boxstyle="round,pad=0.02,rounding_size=0.08",
                facecolor=fill,
                edgecolor=edge,
                linewidth=0.75,
                zorder=2,
            )
            ax3.add_patch(chip)
            ax3.text(
                column_index,
                row_index,
                label,
                ha="center",
                va="center",
                fontsize=6.8,
                color=text_color,
                fontweight="bold",
                zorder=3,
            )
    countries = intervals["country_iso3"].tolist()
    for row_index in range(1, len(countries)):
        if countries[row_index] != countries[row_index - 1]:
            ax3.axhline(
                row_index - 0.5,
                color="#BFC7CD",
                linewidth=0.7,
                zorder=1,
            )
    ax3.set_xticks(
        [0, 1],
        ["Infrastructure direction", "Outcome direction"],
    )
    ax3.set_yticks(np.arange(len(intervals)), interval_labels)
    ax3.set_title(
        "C   Direction concordance across consecutive surveys",
        loc="left",
        pad=9,
    )
    ax3.tick_params(axis="x", top=True, labeltop=True, bottom=False, labelbottom=False)
    for spine in ax3.spines.values():
        spine.set_visible(False)
    ax3.tick_params(axis="y", length=0, pad=6)
    ax3.legend(
        handles=[
            Patch(
                facecolor=ALIGNED_FILL,
                edgecolor=ALIGNED_EDGE,
                label="A  Aligned",
            ),
            Patch(
                facecolor=MISMATCH_FILL,
                edgecolor=MISMATCH_EDGE,
                label="M  Mismatched",
            ),
            Patch(
                facecolor=MIXED_FILL,
                edgecolor=MIXED_EDGE,
                label="—  Flat or mixed",
            ),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, -0.20),
        ncol=3,
        frameon=False,
        columnspacing=1.6,
    )

    fig.subplots_adjust(left=0.12, right=0.985, bottom=0.10, top=0.91)
    outputs = export(fig, "figure_2_cross_scale_triangulation")
    plt.close(fig)
    return outputs


def build_tables(
    estimates: pd.DataFrame,
    meta: pd.DataFrame,
    matched: pd.DataFrame,
    intervals: pd.DataFrame,
    secondary: pd.DataFrame,
) -> list[Path]:
    primary = estimates.loc[
        estimates["model_id"].eq("primary_strict_v022")
        & estimates["status"].eq("PASS")
    ].copy()
    table1 = matched[
        [
            "survey_id",
            "country_name",
            "survey_year",
            "eligible_count",
            "strict_exposure_known_proportion",
            "weighted_double_gap_prevalence",
            "weighted_diarrhoea_prevalence",
            "weighted_strict_ari_prevalence",
        ]
    ].copy()
    table1.to_csv(TABLES / "table_1_survey_characteristics.csv", index=False)

    table2 = primary[
        [
            "survey_id",
            "country_code",
            "survey_year",
            "n",
            "event_count",
            "exposure_0_count",
            "exposure_1_count",
            "pr",
            "ci_low",
            "ci_high",
            "weighted_prev_0",
            "weighted_prev_1",
        ]
    ].copy()
    table2.to_csv(TABLES / "table_2_primary_survey_estimates.csv", index=False)

    table3 = meta.copy()
    table3.to_csv(TABLES / "table_3_meta_and_sensitivity.csv", index=False)
    intervals.to_csv(TABLES / "table_4_interval_concordance.csv", index=False)
    secondary_table = secondary.merge(
        meta[
            [
                "model_id",
                "k",
                "pooled_pr",
                "ci_low",
                "ci_high",
            ]
        ],
        left_on="test_id",
        right_on="model_id",
        how="left",
        validate="one_to_one",
    ).drop(columns="model_id")
    secondary_table.to_csv(TABLES / "table_5_secondary_fdr.csv", index=False)
    return sorted(TABLES.glob("*.csv"))


def main() -> None:
    configure_style()
    FIGURES.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    estimates = pd.read_csv(RESULTS / "survey_model_estimates.csv")
    meta = pd.read_csv(RESULTS / "meta_analysis_summary.csv")
    matched = pd.read_csv(CROSS / "survey_cross_scale_match.csv")
    intervals = pd.read_csv(CROSS / "interval_concordance.csv")
    secondary = pd.read_csv(RESULTS / "secondary_tests_fdr.csv")

    figure_paths = []
    figure_paths.extend(build_forest_figure(estimates, meta))
    figure_paths.extend(build_cross_scale_figure(matched, intervals))
    table_paths = build_tables(estimates, meta, matched, intervals, secondary)

    captions = """# Figure captions

**Figure 1. Survey-specific and pooled associations between the WASH–energy double gap and caregiver-reported diarrhoea.** (A) Adjusted prevalence ratios and 95% confidence intervals from separate complex-survey modified Poisson models, grouped by country. The pooled diamond is the REML random-effects estimate with Hartung–Knapp inference; the prediction interval is reported in Table 3 rather than drawn as a confidence interval. (B) Prespecified diarrhoea sensitivity analyses. Exact estimates and 95% confidence intervals are printed beside both panels. Estimates describe associations, not intervention effects.

**Figure 2. Descriptive cross-scale screening.** (A) Survey-weighted household double-gap prevalence plotted against the same-year national dual-service gap. (B) Survey-weighted caregiver-reported diarrhoea prevalence plotted against the same-year WHO under-five diarrhoeal-disease death rate. Points are connected within country; the first and last survey years are labelled. (C) Direction concordance between consecutive survey rounds, where A denotes aligned, M denotes mismatched, and an em dash denotes flat or mixed direction. Repeated country observations are non-independent. The infrastructure comparison shows construct concordance, not independent validation; the panels do not test ecological or causal effects and must not be used as country or programme scores.
"""
    captions_path = OUTPUT / "figure_captions.md"
    captions_path.write_text(captions, encoding="utf-8")

    inputs = [
        RESULTS / "survey_model_estimates.csv",
        RESULTS / "meta_analysis_summary.csv",
        RESULTS / "secondary_tests_fdr.csv",
        CROSS / "survey_cross_scale_match.csv",
        CROSS / "interval_concordance.csv",
    ]
    manifest = {
        "status": "PASS_PUBLICATION_OUTPUT_BUILD",
        "visual_design_version": "visual_only_v2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "visual_invariants": {
            "analysis_recomputed": False,
            "source_rows_changed": False,
            "effect_estimates_changed": False,
            "figure_palette": "Okabe-Ito with redundant marker and line encodings",
            "formal_outputs": "vector PDF and 600-dpi PNG",
            "accessibility_previews": [
                "grayscale",
                "deuteranopia",
                "protanopia",
            ],
        },
        "figures": [
            {
                "path": str(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in figure_paths
        ],
        "tables": [
            {
                "path": str(path),
                "sha256": sha256(path),
                "rows": len(pd.read_csv(path)),
            }
            for path in table_paths
        ],
        "captions": {
            "path": str(captions_path),
            "sha256": sha256(captions_path),
        },
        "inputs": {str(path): sha256(path) for path in inputs},
    }
    manifest_path = OUTPUT / "publication_output_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
