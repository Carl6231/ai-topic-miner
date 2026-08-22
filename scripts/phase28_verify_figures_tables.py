#!/usr/bin/env python3
"""Automated numerical, export and visible-text QA for Stage 8."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import fitz
import numpy as np
import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "reports" / "manuscript_package_v14_certainty_stability_reconstruction"
ANALYSIS = PKG / "analysis"
FIGURES = PKG / "figures"
SUPP = PKG / "supplementary_figures"
TABLES = PKG / "tables"
SUPP_TABLES = PKG / "supplementary_tables"
SOURCE = PKG / "figure_source_data"

MAIN_STEMS = [
    "figure_1_evidence_lifecycle",
    "figure_2_certainty_stability_plane",
    "figure_3_transition_matrices",
    "figure_4_simulation_gates",
]
SUPP_STEMS = [
    "figure_s1_window_states_certainty",
    "figure_s2_sensitivity_summary",
    "figure_s3_rolling_windows",
    "figure_s4_simulation_cells",
]


def visible_svg_text(path: Path) -> str:
    root = ET.parse(path).getroot()
    parts: list[str] = []
    for element in root.iter():
        if element.tag.endswith("text"):
            parts.extend(piece.strip() for piece in element.itertext() if piece.strip())
    return " ".join(parts)


def main() -> int:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, condition: bool, evidence: str = "") -> None:
        checks.append((name, bool(condition), evidence))

    all_paths: list[tuple[str, Path]] = [(stem, FIGURES) for stem in MAIN_STEMS] + [(stem, SUPP) for stem in SUPP_STEMS]
    add("four main figure stems", len(list(FIGURES.glob("figure_[1-4]_*.svg"))) == 4)
    add("four supplementary figure stems", len(list(SUPP.glob("figure_s[1-4]_*.svg"))) == 4)

    forbidden_visible = [
        "HIGH_CERTAINTY",
        "LOW_STABILITY",
        "WITHIN_WINDOW",
        "STABLE_FAR_FROM_BOUNDARY",
        "BOUNDARY_SENSITIVE_NO_REGIME_SHIFT",
        "GENUINE_REGIME_SHIFT",
        "prob_",
        "country_code",
        "temporal_stability_probability",
        "claim_id",
        "<=",
        ">=",
        "{",
        "}",
    ]

    for stem, directory in all_paths:
        files = [directory / f"{stem}.{ext}" for ext in ("svg", "pdf", "png")]
        add(f"{stem}: export bundle", all(path.exists() and path.stat().st_size > 1000 for path in files))

        svg_text = visible_svg_text(files[0])
        add(f"{stem}: editable SVG text", len(svg_text) > 30 and "<text" in files[0].read_text(encoding="utf-8"))
        add(
            f"{stem}: no code-like visible text",
            not any(token in svg_text for token in forbidden_visible),
            svg_text[:160],
        )

        pdf = fitz.open(files[1])
        pdf_text = " ".join(page.get_text("text") for page in pdf)
        width_mm = pdf[0].rect.width / 72 * 25.4
        height_mm = pdf[0].rect.height / 72 * 25.4
        add(f"{stem}: selectable PDF text", len(pdf_text) > 30)
        add(f"{stem}: publication dimensions", 155 <= width_mm <= 200 and height_mm <= 200, f"{width_mm:.1f} x {height_mm:.1f} mm")
        if stem == "figure_1_evidence_lifecycle":
            page = pdf[0]
            window_words = [
                word
                for word in page.get_text("words")
                if 0.27 <= word[0] / page.rect.width <= 0.49
                and 0.25 <= word[1] / page.rect.height <= 0.78
            ]
            rightmost = max(word[2] / page.rect.width for word in window_words)
            add(
                f"{stem}: window-card text contained",
                rightmost <= 0.48,
                f"rightmost={rightmost:.3f}; limit=0.480",
            )
        pdf.close()

        with Image.open(files[2]) as image:
            dpi = image.info.get("dpi", (0, 0))
            add(f"{stem}: 300 dpi raster preview", min(dpi) >= 299, f"dpi={dpi}; pixels={image.size}")
            add(f"{stem}: adequate raster dimensions", image.width >= 1800 and image.height >= 700, str(image.size))

    add("figure source-data files", len(list(SOURCE.glob("*.csv"))) == 12)
    add("four main CSV tables", len(list(TABLES.glob("table_[1-4]_*.csv"))) == 4)
    add("four main Markdown tables", len(list(TABLES.glob("table_[1-4]_*.md"))) == 4)
    add("six supplementary tables", len(list(SUPP_TABLES.glob("table_s*"))) == 6)

    country = pd.read_csv(ANALYSIS / "country_certainty_stability.csv")
    fig2 = pd.read_csv(SOURCE / "figure_2_source.csv")
    add("Figure 2 source row closure", len(fig2) == len(country) == 138)
    add(
        "Figure 2 category closure",
        fig2["evidence_category"].value_counts().to_dict()
        == country["evidence_category"].value_counts().to_dict(),
    )
    add("Figure 2 strict count", int((fig2["evidence_category"] == "HIGH_CERTAINTY_LOW_STABILITY").sum()) == 49)

    hard = pd.read_csv(SOURCE / "figure_3_source.csv")
    add("Figure 3 hard count closure", int(hard["country_count"].sum()) == 138)
    add("Figure 3 probability mass closure", np.isclose(hard["expected_country_mass"].sum(), 138))

    gate = pd.read_csv(SOURCE / "figure_4_source.csv")
    add("Figure 4 has five gates", len(gate) == 5)
    add("Figure 4 exposes one failed gate", gate["status"].value_counts().to_dict() == {"PASS": 4, "FAIL": 1})
    failed = gate.loc[gate["status"].eq("FAIL")].iloc[0]
    add("Figure 4 failed sensitivity exact", failed["gate"] == "regime_shift_confident_transition_sensitivity" and np.isclose(failed["estimate"], 0.4688888888888889))

    table1 = pd.read_csv(TABLES / "table_1_window_state_summary.csv")
    add("Table 1 has nine compact state rows", len(table1) == 9)
    for column in ["Full 1990-2023, n (%)", "Early 1990-2006, n (%)", "Late 2007-2023, n (%)"]:
        add(f"Table 1 closes: {column}", sum(int(str(value).split()[0]) for value in table1[column]) == 138)
    table2 = pd.read_csv(TABLES / "table_2_primary_certainty_stability_results.csv")
    add("Table 2 primary values exact", int(table2.iloc[0]["Numerator"]) == 49 and int(table2.iloc[0]["Denominator"]) == 78)
    table3 = pd.read_csv(TABLES / "table_3_simulation_validation_gates.csv")
    add("Table 3 gate status exact", table3["Status"].value_counts().to_dict() == {"PASS": 4, "FAIL": 1})
    table4 = pd.read_csv(TABLES / "table_4_evidence_gate_validation.csv")
    add("Table 4 validation rows pass", len(table4) == 5 and table4["Result"].eq("PASS").all())

    legends = (PKG / "figure_legends.md").read_text(encoding="utf-8")
    add("all eight legends present", sum(legends.count(token) for token in ["## Figure ", "## Supplementary Figure "]) == 8)
    add("simulation downgrade in legends", "46.9%" in legends and "exploratory" in legends)
    add("visual QA record present", (PKG / "stage_reviews" / "stage_08_visual_qa.md").exists())

    failed_checks = [name for name, ok, _ in checks if not ok]
    report = {
        "schema_version": "1.0",
        "status": "PASS" if not failed_checks else "FAIL",
        "checks_total": len(checks),
        "checks_passed": sum(ok for _, ok, _ in checks),
        "checks": [
            {"name": name, "status": "PASS" if ok else "FAIL", "evidence": evidence}
            for name, ok, evidence in checks
        ],
        "failed": failed_checks,
    }
    out = PKG / "stage_reviews" / "stage_08_verification.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, ok, evidence in checks:
        suffix = f"\t{evidence}" if evidence and not ok else ""
        print(f"{'PASS' if ok else 'FAIL'}\t{name}{suffix}")
    print(f"SUMMARY\t{report['checks_passed']}/{report['checks_total']}\t{report['status']}")
    return 0 if not failed_checks else 1


if __name__ == "__main__":
    raise SystemExit(main())
