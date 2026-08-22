#!/usr/bin/env python3
"""Create the deterministic method-flow schematic for the revised manuscript."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports" / "manuscript_package_v13_method_revision"
FIGURES = PACKAGE / "figures"
PNG = FIGURES / "Figure_0_auditable_method_workflow.png"
PDF = FIGURES / "Figure_0_auditable_method_workflow.pdf"
MANIFEST = FIGURES / "Figure_0_auditable_method_workflow_manifest.json"

BLUE = "#0072B2"
SKY = "#56B4E9"
GREEN = "#009E73"
ORANGE = "#E69F00"
RED = "#D55E00"
PURPLE = "#CC79A7"
GRAY = "#666666"
LIGHT = "#F5F7F9"


def add_box(
    ax: plt.Axes,
    x: float,
    y: float,
    width: float,
    height: float,
    text: str,
    *,
    edge: str,
    fill: str = LIGHT,
    fontsize: float = 9.0,
    linewidth: float = 1.4,
) -> None:
    patch = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        facecolor=fill,
        edgecolor=edge,
        linewidth=linewidth,
    )
    ax.add_patch(patch)
    ax.text(
        x + width / 2,
        y + height / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        color="#222222",
        linespacing=1.25,
    )


def arrow(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    color: str = GRAY,
    style: str = "-|>",
    linewidth: float = 1.25,
) -> None:
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle=style,
            mutation_scale=12,
            color=color,
            linewidth=linewidth,
            connectionstyle="arc3,rad=0",
        )
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )
    fig, ax = plt.subplots(figsize=(13.5, 7.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.suptitle(
        "Auditable annual-trajectory workflow and prespecified claim gates",
        fontsize=16,
        fontweight="bold",
        y=0.985,
    )

    column_x = [0.025, 0.235, 0.475, 0.775]
    column_widths = [0.175, 0.205, 0.265, 0.20]
    headings = [
        ("1  Public inputs", BLUE),
        ("2  Reproducibility layer", GREEN),
        ("3  Complementary analyses", ORANGE),
        ("4  Interpretation gates", RED),
    ]
    for x, width, (heading, color) in zip(column_x, column_widths, headings, strict=True):
        ax.text(x + width / 2, 0.91, heading, ha="center", va="center", color=color, fontsize=11, fontweight="bold")
        ax.plot([x, x + width], [0.885, 0.885], color=color, lw=2.2)

    add_box(ax, 0.025, 0.66, 0.175, 0.15, "World Bank WDI\nunder-five mortality, CO₂e,\nenergy, GDP and fertility", edge=BLUE, fill="#EAF4FB")
    add_box(ax, 0.025, 0.45, 0.175, 0.13, "Our World in Data\ntotal production-based CO₂\nfor denominator sensitivity", edge=BLUE, fill="#EAF4FB")
    add_box(ax, 0.025, 0.24, 0.175, 0.13, "World Bank carbon-pricing\ndashboard and 2026 report", edge=BLUE, fill="#EAF4FB")
    add_box(ax, 0.025, 0.07, 0.175, 0.10, "Natural Earth 5.1.1\nde facto boundaries", edge=BLUE, fill="#EAF4FB")

    add_box(ax, 0.235, 0.66, 0.205, 0.15, "Normalized country-year table\nimmutable raw files and hashes\nno silent interpolation", edge=GREEN, fill="#EAF8F3")
    add_box(ax, 0.235, 0.44, 0.205, 0.14, "Complete annual trajectories\n1990-2023; log scale\none-breakpoint BIC screen", edge=GREEN, fill="#EAF8F3")
    add_box(ax, 0.235, 0.23, 0.205, 0.13, "Nine-state classification\n±5% practical-stability band\nsmall, moderate or large", edge=GREEN, fill="#EAF8F3")
    add_box(ax, 0.235, 0.07, 0.205, 0.09, "JSON Schema and JSON Lines audit\ncountry-level provenance", edge=GREEN, fill="#EAF8F3", fontsize=8.5)

    add_box(ax, 0.475, 0.69, 0.125, 0.12, "Uncertainty\npaired block bootstrap\nbenchmark methods", edge=ORANGE, fill="#FFF7E5", fontsize=8.5)
    add_box(ax, 0.615, 0.69, 0.125, 0.12, "Validation\nsimulation recovery\ntime splits and rolling windows", edge=ORANGE, fill="#FFF7E5", fontsize=8.5)
    add_box(ax, 0.475, 0.49, 0.125, 0.12, "Decomposition\nKaya LMDI\nexact closure", edge=ORANGE, fill="#FFF7E5", fontsize=8.5)
    add_box(ax, 0.615, 0.49, 0.125, 0.12, "Associations\ntwo-way fixed effects\nGAMM and diagnostics", edge=ORANGE, fill="#FFF7E5", fontsize=8.5)
    add_box(ax, 0.475, 0.29, 0.125, 0.12, "Structure\nGaussian mixture\nclass uncertainty", edge=ORANGE, fill="#FFF7E5", fontsize=8.5)
    add_box(ax, 0.615, 0.29, 0.125, 0.12, "Geography\nMoran's I\nspatial-lag and error models", edge=ORANGE, fill="#FFF7E5", fontsize=8.2)
    add_box(ax, 0.545, 0.08, 0.125, 0.12, "Policy design\nmatched group-time DID\npretrend and balance criteria", edge=PURPLE, fill="#FBEFF7", fontsize=8.2)

    add_box(ax, 0.775, 0.65, 0.20, 0.16, "DESCRIPTIVE SCREEN\ntrajectory state, shape,\nmagnitude and uncertainty", edge=GREEN, fill="#EAF8F3", fontsize=9.3, linewidth=1.8)
    add_box(ax, 0.775, 0.42, 0.20, 0.15, "ASSOCIATIONAL ONLY\npanel, GAMM, mixture and\nspatial results do not identify effects", edge=ORANGE, fill="#FFF7E5", fontsize=9.0, linewidth=1.8)
    add_box(ax, 0.775, 0.19, 0.20, 0.15, "CAUSAL CLAIM GATE\nNot identified when balance\nor pretrend criteria are not met", edge=RED, fill="#FDEDE8", fontsize=9.0, linewidth=1.8)
    add_box(ax, 0.775, 0.045, 0.20, 0.08, "Machine-readable outputs\nfigures, tables and verification report", edge=BLUE, fill="#EAF4FB", fontsize=8.5)

    arrow(ax, (0.205, 0.50), (0.229, 0.50), color=BLUE)
    arrow(ax, (0.445, 0.50), (0.469, 0.50), color=GREEN)
    arrow(ax, (0.746, 0.50), (0.769, 0.50), color=ORANGE)
    for y in [0.735, 0.555, 0.355, 0.14]:
        arrow(ax, (0.440, y), (0.469, y), color=GREEN)
    arrow(ax, (0.670, 0.14), (0.769, 0.265), color=PURPLE)
    arrow(ax, (0.740, 0.73), (0.769, 0.73), color=GREEN)
    arrow(ax, (0.740, 0.50), (0.769, 0.50), color=ORANGE)
    arrow(ax, (0.875, 0.18), (0.875, 0.13), color=RED)

    ax.text(
        0.5,
        0.014,
        "Every output retains source identifiers, analysis parameters and hashes. Failed identification criteria narrow the claim; they are not hidden or overridden.",
        ha="center",
        va="bottom",
        fontsize=8.4,
        color=GRAY,
    )
    fig.subplots_adjust(left=0.015, right=0.985, top=0.91, bottom=0.045)
    fig.savefig(PNG, dpi=300)
    fig.savefig(PDF)
    plt.close(fig)

    manifest = {
        "script": "scripts/phase19_method_flow_schematic.py",
        "generation": "deterministic Matplotlib vector workflow; no generative-image model used",
        "accessibility": "Okabe-Ito-derived palette with redundant headings and labels",
        "outputs": {
            PNG.name: {"sha256": sha256(PNG), "bytes": PNG.stat().st_size},
            PDF.name: {"sha256": sha256(PDF), "bytes": PDF.stat().st_size},
        },
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
