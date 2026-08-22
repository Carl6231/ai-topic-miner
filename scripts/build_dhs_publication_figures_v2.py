#!/usr/bin/env python3
"""Build information-dense publication figures for the DHS WASH-energy study.

This script visualises only previously reported, disclosure-safe results. It does not
fit models, change estimands, or introduce new inferential analyses.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Rectangle


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "reports/dhs_cross_scale/results"
CROSS = ROOT / "reports/dhs_cross_scale/cross_scale"
OUTPUT = ROOT / "reports/dhs_cross_scale/publication_v2"
FIGURES = OUTPUT / "figures"
SOURCE = OUTPUT / "source_data"

INK = "#26333D"
MUTED = "#66747E"
GRID = "#DCE3E7"
ROW_BAND = "#F5F7F8"
BLUE = "#1479B8"
BLUE_LIGHT = "#DCECF6"
TEAL = "#16866F"
TEAL_LIGHT = "#DDEFEA"
ORANGE = "#D66A1F"
ORANGE_LIGHT = "#FBE8D9"
PURPLE = "#9A6FB0"
PURPLE_LIGHT = "#EEE6F2"
GREY = "#7B8794"
GREY_LIGHT = "#EDF0F2"

COUNTRY_COLORS = {
    "KEN": "#1479B8",
    "LBR": "#D89000",
    "NER": "#16866F",
    "NPL": "#B96F9F",
    "ZMB": "#C85B16",
}
COUNTRY_MARKERS = {"KEN": "o", "LBR": "s", "NER": "^", "NPL": "D", "ZMB": "P"}
COUNTRY_STYLES = {
    "KEN": "-",
    "LBR": "--",
    "NER": "-.",
    "NPL": ":",
    "ZMB": (0, (3, 1, 1, 1)),
}
COUNTRY_NAMES = {
    "KEN": "Kenya",
    "LBR": "Liberia",
    "NER": "Niger",
    "NPL": "Nepal",
    "ZMB": "Zambia",
}


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "font.size": 7.0,
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.edgecolor": INK,
            "axes.labelsize": 7.3,
            "axes.titlesize": 8.2,
            "axes.titleweight": "semibold",
            "xtick.color": INK,
            "ytick.color": INK,
            "xtick.labelsize": 6.3,
            "ytick.labelsize": 6.3,
            "legend.fontsize": 6.2,
            "axes.linewidth": 0.65,
            "xtick.major.width": 0.65,
            "ytick.major.width": 0.65,
            "xtick.major.size": 2.7,
            "ytick.major.size": 2.7,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.03,
            "savefig.facecolor": "white",
        }
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def color_vision_preview(image: Image.Image, matrix: tuple[float, ...]) -> Image.Image:
    return image.convert("RGB").convert("RGB", matrix)


def export(fig: plt.Figure, stem: str) -> list[Path]:
    paths = {
        "pdf": FIGURES / f"{stem}.pdf",
        "svg": FIGURES / f"{stem}.svg",
        "png": FIGURES / f"{stem}.png",
        "tiff": FIGURES / f"{stem}.tiff",
    }
    fig.savefig(paths["pdf"], facecolor="white")
    fig.savefig(paths["svg"], facecolor="white")
    fig.savefig(paths["png"], dpi=600, facecolor="white")
    fig.savefig(paths["tiff"], dpi=600, facecolor="white", pil_kwargs={"compression": "tiff_lzw"})

    previews = {
        "grayscale": FIGURES / f"{stem}_grayscale_preview.png",
        "deuteranopia": FIGURES / f"{stem}_deuteranopia_preview.png",
        "protanopia": FIGURES / f"{stem}_protanopia_preview.png",
    }
    with Image.open(paths["png"]) as image:
        image.convert("L").save(previews["grayscale"], dpi=(300, 300))
        color_vision_preview(
            image,
            (0.625, 0.375, 0.0, 0.0, 0.700, 0.300, 0.0, 0.0, 0.000, 0.300, 0.700, 0.0),
        ).save(previews["deuteranopia"], dpi=(300, 300))
        color_vision_preview(
            image,
            (0.567, 0.433, 0.0, 0.0, 0.558, 0.442, 0.0, 0.0, 0.000, 0.242, 0.758, 0.0),
        ).save(previews["protanopia"], dpi=(300, 300))
    return [*paths.values(), *previews.values()]


def panel_label(ax: plt.Axes, label: str, x: float = -0.09, y: float = 1.04) -> None:
    ax.text(
        x,
        y,
        label,
        transform=ax.transAxes,
        fontsize=8.2,
        fontweight="bold",
        va="bottom",
        ha="left",
        clip_on=False,
    )


def rounded_box(
    ax: plt.Axes,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    facecolor: str,
    edgecolor: str,
    title: str,
    body: str,
    title_color: str = INK,
    body_color: str = INK,
    title_size: float = 7.2,
    body_size: float = 6.2,
) -> None:
    box = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.012,rounding_size=0.025",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=0.9,
    )
    ax.add_patch(box)
    ax.text(
        x + width * 0.06,
        y + height * 0.69,
        title,
        color=title_color,
        fontsize=title_size,
        fontweight="semibold",
        va="center",
        ha="left",
    )
    ax.text(
        x + width * 0.06,
        y + height * 0.37,
        body,
        color=body_color,
        fontsize=body_size,
        va="center",
        ha="left",
        linespacing=1.25,
    )


def arrow(ax: plt.Axes, start: tuple[float, float], end: tuple[float, float]) -> None:
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=9,
            linewidth=1.0,
            color=GREY,
            shrinkA=1,
            shrinkB=1,
        )
    )


def build_figure_1_design() -> list[Path]:
    fig = plt.figure(figsize=(7.2, 5.25))
    grid = fig.add_gridspec(
        2,
        2,
        width_ratios=[1.12, 0.88],
        height_ratios=[1.0, 1.0],
        wspace=0.18,
        hspace=0.27,
    )
    ax_a = fig.add_subplot(grid[0, 0])
    ax_b = fig.add_subplot(grid[0, 1])
    ax_c = fig.add_subplot(grid[1, 0])
    ax_d = fig.add_subplot(grid[1, 1])
    for ax in (ax_a, ax_b, ax_c, ax_d):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

    panel_label(ax_a, "a", x=-0.02, y=1.01)
    ax_a.text(0.04, 0.96, "Two data scales, matched by country and year", fontsize=8.2, fontweight="semibold", va="top")
    rounded_box(
        ax_a,
        0.04,
        0.55,
        0.40,
        0.27,
        facecolor=BLUE_LIGHT,
        edgecolor=BLUE,
        title="DHS children’s records",
        body="16 surveys · 5 countries\n124,329 children aged 0–59 months",
        title_color=BLUE,
    )
    rounded_box(
        ax_a,
        0.56,
        0.55,
        0.40,
        0.27,
        facecolor=TEAL_LIGHT,
        edgecolor=TEAL,
        title="National annual indicators",
        body="WHO GHE mortality\nWDI/JMP service access",
        title_color=TEAL,
    )
    arrow(ax_a, (0.24, 0.53), (0.24, 0.36))
    arrow(ax_a, (0.76, 0.53), (0.76, 0.36))
    rounded_box(
        ax_a,
        0.16,
        0.10,
        0.68,
        0.23,
        facecolor=GREY_LIGHT,
        edgecolor=GREY,
        title="Disclosure-safe same-year linkage",
        body="Survey summaries matched exactly to national indicators\nNo microdata or GPS coordinates leave the restricted workspace",
        title_color=INK,
    )

    panel_label(ax_b, "b", x=-0.02, y=1.01)
    ax_b.text(0.04, 0.96, "Prespecified participant and survey gates", fontsize=8.2, fontweight="semibold", va="top")
    flow = [
        ("Descriptive inventory", "124,329 children\n16 surveys", BLUE_LIGHT, BLUE),
        ("Strict exposure ready", "113,291 children\n91.1% of inventory", PURPLE_LIGHT, PURPLE),
        ("Primary complete case", "109,456 children\n15 eligible surveys", TEAL_LIGHT, TEAL),
    ]
    y_positions = [0.68, 0.39, 0.10]
    for (title, body, fill, edge), y in zip(flow, y_positions):
        rounded_box(
            ax_b,
            0.12,
            y,
            0.76,
            0.19,
            facecolor=fill,
            edgecolor=edge,
            title=title,
            body=body,
            title_color=edge,
        )
    arrow(ax_b, (0.50, 0.67), (0.50, 0.59))
    arrow(ax_b, (0.50, 0.38), (0.50, 0.30))

    panel_label(ax_c, "c", x=-0.02, y=1.01)
    ax_c.text(0.04, 0.96, "Transparent four-state household exposure", fontsize=8.2, fontweight="semibold", va="top")
    ax_c.text(0.56, 0.84, "Energy gap", fontsize=6.6, fontweight="semibold", ha="center")
    ax_c.text(0.56, 0.78, "No", fontsize=6.2, ha="center")
    ax_c.text(0.82, 0.78, "Yes", fontsize=6.2, ha="center")
    ax_c.text(0.11, 0.50, "WASH gap", fontsize=6.6, fontweight="semibold", rotation=90, va="center")
    ax_c.text(0.25, 0.62, "No", fontsize=6.2, ha="center")
    ax_c.text(0.25, 0.33, "Yes", fontsize=6.2, ha="center")
    states = [
        (0.39, 0.51, "Adequate\nboth", GREY_LIGHT, GREY),
        (0.66, 0.51, "Energy-only\ngap", ORANGE_LIGHT, ORANGE),
        (0.39, 0.22, "WASH-only\ngap", BLUE_LIGHT, BLUE),
        (0.66, 0.22, "Double\ngap", TEAL_LIGHT, TEAL),
    ]
    for x, y, label, fill, edge in states:
        box = FancyBboxPatch(
            (x, y),
            0.23,
            0.20,
            boxstyle="round,pad=0.01,rounding_size=0.025",
            facecolor=fill,
            edgecolor=edge,
            linewidth=0.9,
        )
        ax_c.add_patch(box)
        ax_c.text(x + 0.115, y + 0.10, label, ha="center", va="center", fontsize=6.5, fontweight="semibold", color=edge)
    ax_c.text(0.39, 0.08, "Primary contrast: double gap vs all other households", fontsize=6.2, color=MUTED)

    panel_label(ax_d, "d", x=-0.02, y=1.01)
    ax_d.text(0.04, 0.96, "Evidence chain and interpretation boundary", fontsize=8.2, fontweight="semibold", va="top")
    stages = [
        ("Survey-specific models", "Complex-survey adjusted PRs"),
        ("Random-effects synthesis", "Pooled mean + prediction interval"),
        ("Diagnostics", "Sensitivity · ARI · negative control · four states"),
        ("Cross-scale screen", "Construct concordance · trajectory mismatch"),
    ]
    y = 0.72
    for index, (title, body) in enumerate(stages):
        rounded_box(
            ax_d,
            0.08,
            y,
            0.84,
            0.14,
            facecolor=BLUE_LIGHT if index < 2 else TEAL_LIGHT,
            edgecolor=BLUE if index < 2 else TEAL,
            title=title,
            body=body,
            title_color=BLUE if index < 2 else TEAL,
            title_size=6.8,
            body_size=5.9,
        )
        if index < len(stages) - 1:
            arrow(ax_d, (0.50, y - 0.005), (0.50, y - 0.075))
        y -= 0.19
    boundary = FancyBboxPatch(
        (0.08, 0.02),
        0.84,
        0.11,
        boxstyle="round,pad=0.012,rounding_size=0.025",
        facecolor=ORANGE_LIGHT,
        edgecolor=ORANGE,
        linewidth=1.0,
    )
    ax_d.add_patch(boundary)
    ax_d.text(
        0.50,
        0.075,
        "Association and descriptive screening only\nNo intervention effect, prevented deaths, or country ranking",
        fontsize=6.1,
        color="#9A430D",
        fontweight="semibold",
        ha="center",
        va="center",
        linespacing=1.2,
    )

    fig.subplots_adjust(left=0.045, right=0.985, bottom=0.045, top=0.975)
    return export(fig, "figure_1_study_design_and_evidence_chain")


def forest_axis(
    ax: plt.Axes,
    labels: list[str],
    estimates: np.ndarray,
    low: np.ndarray,
    high: np.ndarray,
    y: np.ndarray,
    *,
    highlight: int | None = None,
    xlim: tuple[float, float] = (0.55, 2.4),
    xlabel: str = "Prevalence ratio",
) -> None:
    for index, (estimate, lo, hi, y_value) in enumerate(zip(estimates, low, high, y)):
        active = highlight is not None and index == highlight
        color = BLUE if active else INK
        ax.errorbar(
            estimate,
            y_value,
            xerr=[[estimate - lo], [hi - estimate]],
            fmt="D" if active else "o",
            color=color,
            ecolor=color if active else GREY,
            elinewidth=1.2 if active else 0.8,
            capsize=2.1 if active else 1.6,
            capthick=1.0 if active else 0.75,
            markersize=4.4 if active else 3.1,
            zorder=3,
        )
    ax.axvline(1, color="#AAB3BA", linestyle=(0, (3, 2)), linewidth=0.7)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    ax.set_yticks(y, labels)
    ax.set_xlabel(xlabel)
    ax.tick_params(axis="y", length=0, pad=4)
    ax.xaxis.set_minor_locator(mpl.ticker.NullLocator())


def build_figure_2_association(
    estimates: pd.DataFrame,
    meta: pd.DataFrame,
    secondary: pd.DataFrame,
) -> list[Path]:
    primary = estimates.loc[
        estimates["model_id"].eq("primary_strict_v022") & estimates["status"].eq("PASS")
    ].sort_values(["country_code", "survey_year"])
    pooled = meta.loc[
        meta["model_id"].eq("primary_strict_v022") & meta["method"].eq("REML")
    ].iloc[0]

    fig = plt.figure(figsize=(7.2, 5.85))
    outer = fig.add_gridspec(2, 2, width_ratios=[1.43, 1.0], height_ratios=[1.12, 0.88], wspace=0.48, hspace=0.48)
    ax_a = fig.add_subplot(outer[:, 0])
    ax_b = fig.add_subplot(outer[0, 1])
    ax_c = fig.add_subplot(outer[1, 1])

    country_names = {"KE": "Kenya", "LB": "Liberia", "NI": "Niger", "NP": "Nepal", "ZM": "Zambia"}
    labels: list[str] = []
    y_values: list[float] = []
    group_spans: list[tuple[float, float]] = []
    current_y = len(primary) + 1.5
    previous_country = None
    for row in primary.itertuples():
        if previous_country is not None and row.country_code != previous_country:
            current_y -= 0.52
        labels.append(f"{country_names[row.country_code]}  {int(row.survey_year)}")
        y_values.append(current_y)
        if row.country_code != previous_country:
            group_spans.append((row.country_code, current_y))
        current_y -= 1
        previous_country = row.country_code
    y = np.asarray(y_values)
    pooled_y = current_y - 0.55

    for index, (_, top) in enumerate(group_spans):
        if index % 2 == 1:
            bottom = group_spans[index + 1][1] + 0.45 if index + 1 < len(group_spans) else pooled_y + 1.05
            ax_a.axhspan(bottom, top + 0.45, color=ROW_BAND, zorder=0)

    forest_axis(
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
        linewidth=6.2,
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
        capthick=1.1,
        markersize=5.0,
        zorder=4,
    )
    ax_a.axhline(pooled_y + 0.58, color=GRID, linewidth=0.7)
    ax_a.set_yticks(np.r_[y, pooled_y], labels + ["Pooled REML"])
    ax_a.set_ylim(pooled_y - 1.45, y.max() + 0.75)
    ax_a.get_yticklabels()[-1].set_fontweight("semibold")
    ax_a.set_title("Survey-specific estimates and pooled transportability", loc="left", pad=8)
    panel_label(ax_a, "a")
    ax_a.text(
        0.02,
        pooled_y - 0.62,
        (
            f"Mean {pooled['pooled_pr']:.3f} ({pooled['ci_low']:.3f}–{pooled['ci_high']:.3f})\n"
            f"95% prediction interval {pooled['prediction_low']:.3f}–{pooled['prediction_high']:.3f}; "
            f"I² = {pooled['i2']:.1f}%"
        ),
        transform=ax_a.get_yaxis_transform(),
        fontsize=5.8,
        color=MUTED,
        va="top",
    )
    ax_a.text(
        pooled["prediction_high"] * 1.025,
        pooled_y,
        "95% prediction interval",
        fontsize=5.6,
        color=MUTED,
        va="center",
        ha="left",
    )

    diagnostic_order = [
        ("primary_strict_v022", "Primary"),
        ("broad_water_v022", "Broad water"),
        ("wealth_replacement_v022", "DHS wealth"),
        ("no_ses_v022", "No SES score"),
        ("primary_strict_v023", "v023 strata"),
        ("strict_ari_v022", "Strict ARI"),
        ("negative_control_child_sex_v022", "Child-sex control"),
    ]
    diagnostic = meta.set_index("model_id").loc[[key for key, _ in diagnostic_order]].reset_index()
    diagnostic["label"] = [label for _, label in diagnostic_order]
    y_b = np.arange(len(diagnostic))[::-1]
    forest_axis(
        ax_b,
        diagnostic["label"].tolist(),
        diagnostic["pooled_pr"].to_numpy(),
        diagnostic["ci_low"].to_numpy(),
        diagnostic["ci_high"].to_numpy(),
        y_b,
        highlight=0,
        xlim=(0.75, 1.65),
        xlabel="Pooled prevalence ratio",
    )
    ax_b.set_title("Robustness and outcome diagnostics", loc="left", pad=8)
    panel_label(ax_b, "b")
    ax_b.axhline(1.5, color=GRID, linewidth=0.7)
    ax_b.text(
        0.99,
        1.015,
        "ARI and child-sex control: null",
        transform=ax_b.transAxes,
        ha="right",
        va="bottom",
        fontsize=5.7,
        color=MUTED,
    )

    four_state_ids = [
        ("four_state_wash_only_gap_vs_adequate", "WASH-only gap"),
        ("four_state_energy_only_gap_vs_adequate", "Energy-only gap"),
        ("four_state_double_gap_vs_adequate", "Double gap"),
    ]
    four_state = meta.set_index("model_id").loc[[key for key, _ in four_state_ids]].reset_index()
    four_state["label"] = [label for _, label in four_state_ids]
    four_state = four_state.merge(
        secondary.rename(columns={"test_id": "model_id"})[["model_id", "p_fdr"]],
        on="model_id",
        how="left",
        validate="one_to_one",
    )
    y_c = np.arange(len(four_state))[::-1]
    for index, row in four_state.iterrows():
        active = row["p_fdr"] < 0.05
        color = TEAL if active else INK
        ax_c.errorbar(
            row["pooled_pr"],
            y_c[index],
            xerr=[[row["pooled_pr"] - row["ci_low"]], [row["ci_high"] - row["pooled_pr"]]],
            fmt="D" if active else "o",
            color=color,
            ecolor=color if active else GREY,
            elinewidth=1.2 if active else 0.8,
            capsize=2.1,
            markersize=4.5 if active else 3.3,
            zorder=3,
        )
    ax_c.axvline(1, color="#AAB3BA", linestyle=(0, (3, 2)), linewidth=0.7)
    ax_c.set_xscale("log")
    ax_c.set_xlim(0.82, 1.78)
    ax_c.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    state_labels = [
        f"{row.label}  ·  FDR p = {row.p_fdr:.3f}"
        for row in four_state.itertuples()
    ]
    ax_c.set_yticks(y_c, state_labels)
    ax_c.tick_params(axis="y", length=0, pad=4)
    ax_c.set_xlabel("Prevalence ratio vs adequate in both domains")
    ax_c.set_title("Four-state decomposition", loc="left", pad=8)
    panel_label(ax_c, "c")
    ax_c.get_yticklabels()[-1].set_color(TEAL)
    ax_c.get_yticklabels()[-1].set_fontweight("semibold")
    ax_c.text(0.99, 1.015, "Double gap retained after FDR control", transform=ax_c.transAxes, ha="right", va="bottom", fontsize=5.7, color=TEAL, fontweight="semibold")

    fig.subplots_adjust(left=0.165, right=0.985, bottom=0.095, top=0.95)
    return export(fig, "figure_2_association_robustness_and_diagnostics")


def spearman_rho(frame: pd.DataFrame, x: str, y: str) -> tuple[float, int]:
    clean = frame[[x, y]].dropna()
    return float(clean[x].rank().corr(clean[y].rank())), len(clean)


def build_figure_3_cross_scale(matched: pd.DataFrame, intervals: pd.DataFrame) -> list[Path]:
    fig = plt.figure(figsize=(7.2, 6.0))
    grid = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.92], width_ratios=[1.05, 0.95], hspace=0.47, wspace=0.35)
    ax_a = fig.add_subplot(grid[0, 0])
    ax_b = fig.add_subplot(grid[0, 1])
    ax_c = fig.add_subplot(grid[1, 0])
    ax_d = fig.add_subplot(grid[1, 1])

    label_offsets = {
        "KEN": ((4, 4), (-4, 6)),
        "LBR": ((4, 6), (4, -12)),
        "NER": ((5, -13), (4, 5)),
        "NPL": ((4, 4), (4, 4)),
        "ZMB": ((5, 6), (5, -14)),
    }
    for country_iso3, country in matched.groupby("country_iso3", sort=True):
        country = country.sort_values("survey_year")
        color = COUNTRY_COLORS[country_iso3]
        ax_a.plot(
            country["national_dual_service_gap"],
            country["weighted_double_gap_prevalence"] * 100,
            marker=COUNTRY_MARKERS[country_iso3],
            linestyle=COUNTRY_STYLES[country_iso3],
            linewidth=1.05,
            markersize=4.0,
            color=color,
            alpha=0.94,
        )
        ax_b.plot(
            country["diarrhoeal_death_rate_per_100k"],
            country["weighted_diarrhoea_prevalence"] * 100,
            marker=COUNTRY_MARKERS[country_iso3],
            linestyle=COUNTRY_STYLES[country_iso3],
            linewidth=1.05,
            markersize=4.0,
            color=color,
            alpha=0.94,
        )
        for index, row in enumerate((country.iloc[0], country.iloc[-1])):
            offset = label_offsets[country_iso3][index]
            for ax, x_value, y_value in (
                (ax_a, row.national_dual_service_gap, row.weighted_double_gap_prevalence * 100),
                (ax_b, row.diarrhoeal_death_rate_per_100k, row.weighted_diarrhoea_prevalence * 100),
            ):
                ax.annotate(
                    str(int(row.survey_year)),
                    (x_value, y_value),
                    xytext=offset,
                    textcoords="offset points",
                    fontsize=5.2,
                    color=color,
                    fontweight="semibold",
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.74, "pad": 0.2},
                    clip_on=False,
                )

    rho_infra, n_infra = spearman_rho(matched, "national_dual_service_gap", "weighted_double_gap_prevalence")
    rho_outcome, n_outcome = spearman_rho(matched, "diarrhoeal_death_rate_per_100k", "weighted_diarrhoea_prevalence")
    ax_a.set_xlabel("National dual-service gap (%)")
    ax_a.set_ylabel("Household double-gap prevalence (%)")
    ax_a.set_title(f"Infrastructure concordance  ·  ρ = {rho_infra:.3f}, n = {n_infra}", loc="left", pad=8)
    panel_label(ax_a, "a")
    ax_b.set_xscale("log")
    ax_b.set_xlabel("Under-five diarrhoeal death rate (per 100,000)")
    ax_b.set_ylabel("Reported diarrhoea prevalence (%)")
    ax_b.set_title(f"Morbidity–mortality concordance  ·  ρ = {rho_outcome:.3f}, n = {n_outcome}", loc="left", pad=8)
    panel_label(ax_b, "b")
    for ax in (ax_a, ax_b):
        ax.grid(which="major", axis="both", color=GRID, linewidth=0.42, alpha=0.8)
        ax.set_axisbelow(True)
    handles = [
        Line2D(
            [0],
            [0],
            color=COUNTRY_COLORS[country],
            marker=COUNTRY_MARKERS[country],
            linestyle=COUNTRY_STYLES[country],
            linewidth=1.0,
            markersize=3.8,
            label=COUNTRY_NAMES[country],
        )
        for country in COUNTRY_COLORS
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=5, frameon=False, handlelength=2.0, columnspacing=1.15)

    correlation_specs = [
        ("Infrastructure gaps", "national_dual_service_gap", "weighted_double_gap_prevalence"),
        ("Diarrhoea–mortality", "diarrhoeal_death_rate_per_100k", "weighted_diarrhoea_prevalence"),
        ("ARI–LRI mortality", "lri_death_rate_per_100k", "weighted_strict_ari_prevalence"),
        ("PR–mortality", "diarrhoeal_death_rate_per_100k", "primary_log_pr"),
    ]
    correlation_rows = []
    for label, x, y in correlation_specs:
        rho, n = spearman_rho(matched, x, y)
        correlation_rows.append({"comparison": label, "rho": rho, "n": n})
    correlation = pd.DataFrame(correlation_rows)
    y_c = np.arange(len(correlation))[::-1]
    ax_c.axvline(0, color="#AAB3BA", linewidth=0.7)
    ax_c.hlines(y_c, 0, correlation["rho"], color=[TEAL if value > 0.5 else GREY for value in correlation["rho"]], linewidth=2.0)
    ax_c.scatter(correlation["rho"], y_c, s=28, color=[TEAL if value > 0.5 else INK for value in correlation["rho"]], zorder=3)
    for y_value, row in zip(y_c, correlation.itertuples()):
        ax_c.text(
            0.98,
            y_value,
            f"ρ = {row.rho:.3f}  ·  n = {row.n}",
            transform=ax_c.get_yaxis_transform(),
            ha="right",
            va="center",
            fontsize=5.8,
            color=TEAL if row.rho > 0.5 else MUTED,
            fontweight="semibold" if row.rho > 0.5 else "normal",
        )
    ax_c.set_xlim(-0.25, 1.0)
    ax_c.set_yticks(y_c, correlation["comparison"])
    ax_c.tick_params(axis="y", length=0, pad=4)
    ax_c.set_xlabel("Spearman rank correlation")
    ax_c.set_title("Four descriptive cross-scale checks", loc="left", pad=8)
    panel_label(ax_c, "c")
    ax_c.spines["left"].set_visible(False)

    interval_labels = [f"{row.country_iso3} {int(row.start_year)}–{int(row.end_year)}" for row in intervals.itertuples()]
    ax_d.set_xlim(-0.45, 1.45)
    ax_d.set_ylim(len(intervals) - 0.35, -0.65)
    for row_index in range(len(intervals)):
        if row_index % 2 == 1:
            ax_d.axhspan(row_index - 0.5, row_index + 0.5, color=ROW_BAND, zorder=0)
    direction_columns = ["infrastructure_direction", "outcome_direction"]
    for row_index, row in intervals.reset_index(drop=True).iterrows():
        for column_index, column in enumerate(direction_columns):
            status = row[column]
            if status == "aligned":
                fill, edge, text_color, label = TEAL_LIGHT, TEAL, TEAL, "A"
            elif status == "mismatched":
                fill, edge, text_color, label = ORANGE_LIGHT, ORANGE, "#9A430D", "M"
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
            ax_d.add_patch(chip)
            ax_d.text(column_index, row_index, label, ha="center", va="center", fontsize=6.5, color=text_color, fontweight="bold")
    ax_d.set_xticks([0, 1], ["Infrastructure", "Outcome"])
    ax_d.set_yticks(np.arange(len(intervals)), interval_labels)
    ax_d.tick_params(axis="x", top=True, labeltop=True, bottom=False, labelbottom=False)
    ax_d.tick_params(axis="y", length=0, pad=4, labelsize=5.7)
    for spine in ax_d.spines.values():
        spine.set_visible(False)
    aligned_infra = int((intervals["infrastructure_direction"] == "aligned").sum())
    aligned_outcome = int((intervals["outcome_direction"] == "aligned").sum())
    mismatched_outcome = int((intervals["outcome_direction"] == "mismatched").sum())
    ax_d.set_title(
        "Interval direction concordance\n"
        f"Infrastructure {aligned_infra}/11 aligned · Outcome {aligned_outcome}/11 aligned, {mismatched_outcome} mismatched",
        loc="left",
        pad=9,
        fontsize=7.2,
        linespacing=1.45,
    )
    panel_label(ax_d, "d")
    ax_d.legend(
        handles=[
            Patch(facecolor=TEAL_LIGHT, edgecolor=TEAL, label="A  Aligned"),
            Patch(facecolor=ORANGE_LIGHT, edgecolor=ORANGE, label="M  Mismatched"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, -0.18),
        ncol=2,
        frameon=False,
        fontsize=5.8,
    )

    fig.subplots_adjust(left=0.115, right=0.985, bottom=0.085, top=0.91)
    SOURCE.mkdir(parents=True, exist_ok=True)
    correlation.to_csv(SOURCE / "figure_3_cross_scale_correlations.csv", index=False)
    return export(fig, "figure_3_cross_scale_screening")


def main() -> None:
    configure_style()
    FIGURES.mkdir(parents=True, exist_ok=True)
    SOURCE.mkdir(parents=True, exist_ok=True)

    estimates = pd.read_csv(RESULTS / "survey_model_estimates.csv")
    meta = pd.read_csv(RESULTS / "meta_analysis_summary.csv")
    secondary = pd.read_csv(RESULTS / "secondary_tests_fdr.csv")
    matched = pd.read_csv(CROSS / "survey_cross_scale_match.csv")
    intervals = pd.read_csv(CROSS / "interval_concordance.csv")

    outputs: list[Path] = []
    outputs.extend(build_figure_1_design())
    outputs.extend(build_figure_2_association(estimates, meta, secondary))
    outputs.extend(build_figure_3_cross_scale(matched, intervals))

    figure_contract = {
        "backend": "Python/matplotlib",
        "new_analysis": False,
        "figure_1": {
            "archetype": "schematic-led composite",
            "core_conclusion": "The study links a prespecified repeated-survey household analysis to a separate descriptive national-scale screen without crossing the causal boundary.",
            "panels": {
                "a": "data sources and same-year linkage",
                "b": "participant and survey gates",
                "c": "four-state exposure definition",
                "d": "evidence chain and use boundary",
            },
        },
        "figure_2": {
            "archetype": "asymmetric quantitative grid",
            "core_conclusion": "The pooled diarrhoea association is modest and robust on average, but not universal, and is constrained by null diagnostic outcomes and a prediction interval that includes one.",
            "panels": {
                "a": "survey-specific effects, pooled mean, and prediction interval",
                "b": "coding and design sensitivity plus ARI and negative control",
                "c": "four-state decomposition with FDR status",
            },
        },
        "figure_3": {
            "archetype": "quantitative grid",
            "core_conclusion": "Infrastructure measures track across scales more consistently than morbidity and mortality trajectories.",
            "panels": {
                "a": "household-national infrastructure trajectories",
                "b": "household morbidity-national mortality trajectories",
                "c": "four descriptive cross-scale correlations",
                "d": "interval direction concordance",
            },
        },
        "reviewer_risks": [
            "All cross-scale statistics are descriptive and use repeated, non-independent observations.",
            "Prediction intervals are not individual risk intervals.",
            "The four-state pattern is not a biological interaction or dose-response test.",
            "No figure supports intervention effects, prevented-death estimates, or country ranking.",
        ],
    }
    (OUTPUT / "figure_contract.json").write_text(json.dumps(figure_contract, indent=2), encoding="utf-8")

    manifest = {
        "files": [
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in sorted(outputs)
        ]
    }
    (OUTPUT / "figure_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Built {len(outputs)} figure files in {FIGURES}")


if __name__ == "__main__":
    main()
