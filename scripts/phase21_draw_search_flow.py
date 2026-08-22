"""Draw the deterministic v14 novelty-search flow schematic."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch


PROJECT = Path(__file__).resolve().parents[1]
OUTPUT = (
    PROJECT
    / "reports/manuscript_package_v14_certainty_stability_reconstruction/literature/prisma_search_flow.png"
)


def box(ax, y, text, color, width=0.78, height=0.115):
    x = (1 - width) / 2
    patch = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.012,rounding_size=0.012",
        linewidth=1.2,
        edgecolor="#2F3E46",
        facecolor=color,
    )
    ax.add_patch(patch)
    ax.text(0.5, y + height / 2, text, ha="center", va="center", fontsize=10.5)


def main():
    fig, ax = plt.subplots(figsize=(8.2, 10), dpi=180)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title(
        "Targeted novelty-search and verification flow",
        fontsize=15,
        fontweight="bold",
        pad=15,
    )
    ax.text(
        0.5,
        0.96,
        "Search date: 18 July 2026 | Scoping assessment, not an effect review",
        ha="center",
        va="center",
        fontsize=9.5,
        color="#44525C",
    )

    items = [
        (0.80, "20 source-query runs attempted\n5 services × 4 query families", "#E8F1F8"),
        (0.63, "16 runs successful; 4 Semantic Scholar runs rate-limited\n1,410 retrieval instances", "#E8F1F8"),
        (0.46, "1,278 DOI/title-normalized records\n128 algorithmically prioritized (keyword score ≥2)", "#E9F5EE"),
        (0.29, "19 near neighbours manually coded\n10 machine-retrieved + 9 targeted/citation-chained", "#FFF1D6"),
        (0.12, "19/19 DOI records verified\n0 direct | 0 strong | 8 partial | 9 background | 2 context", "#FBE7E7"),
    ]
    for index, (y, text, color) in enumerate(items):
        box(ax, y, text, color)
        if index < len(items) - 1:
            ax.annotate(
                "",
                xy=(0.5, y - 0.075),
                xytext=(0.5, y - 0.035),
                arrowprops={"arrowstyle": "-|>", "lw": 1.4, "color": "#52616B"},
            )

    ax.text(
        0.5,
        0.035,
        "Decision: defend the integrated certainty–stability distinction; prohibit broad firstness claims.",
        ha="center",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color="#7A1F1F",
    )
    fig.savefig(OUTPUT, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(OUTPUT)


if __name__ == "__main__":
    main()
