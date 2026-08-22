#!/usr/bin/env python3
"""Deterministic integrity checks for the canonical manuscript."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "reports/ars_pipeline/stage5_finalize/manuscript_final_canonical.md"
TABLE_DIR = ROOT / "reports/dhs_cross_scale/publication/tables"
PIPELINE = ROOT / "reports/ars_pipeline/pipeline_state.json"


def rows(name: str) -> list[dict[str, str]]:
    with (TABLE_DIR / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    text = FINAL.read_text(encoding="utf-8")
    pipeline = json.loads(PIPELINE.read_text(encoding="utf-8"))
    primary = next(r for r in rows("table_3_meta_and_sensitivity.csv") if r["model_id"] == "primary_strict_v022")
    ari = next(r for r in rows("table_3_meta_and_sensitivity.csv") if r["model_id"] == "strict_ari_v022")
    negative = next(
        r for r in rows("table_3_meta_and_sensitivity.csv") if r["model_id"] == "negative_control_child_sex_v022"
    )
    double_state = next(
        r for r in rows("table_5_secondary_fdr.csv") if r["test_id"] == "four_state_double_gap_vs_adequate"
    )

    require(text.startswith("# WASH–Energy Double Gaps"), "canonical title missing")
    require("## Abstract" in text and "**Keywords:**" in text, "structured abstract or keywords missing")
    for number in range(1, 6):
        require(f"### Table {number}." in text, f"Table {number} missing")
        require(f"Table {number}" in text.split("## Results", 1)[1].split("## Discussion", 1)[0], f"Table {number} not called out")
    for number in (1, 2):
        require(f"**Figure {number}." in text, f"Figure {number} legend missing")
        require(f"Figure {number}" in text.split("## Results", 1)[1].split("## Discussion", 1)[0], f"Figure {number} not called out")

    required_numbers = [
        f'{float(primary["pooled_pr"]):.3f}',
        f'{float(primary["ci_low"]):.3f}',
        f'{float(primary["ci_high"]):.3f}',
        f'{float(primary["prediction_low"]):.3f}',
        f'{float(primary["prediction_high"]):.3f}',
        f'{float(ari["pooled_pr"]):.3f}',
        f'{float(negative["pooled_pr"]):.3f}',
        f'{float(double_state["pooled_pr"]):.3f}',
        f'{float(double_state["p_fdr"]):.4f}',
        "109,456",
        "113,291",
        "124,329",
    ]
    for value in required_numbers:
        require(value in text, f"locked value missing from canonical manuscript: {value}")

    require("five selected countries" in text.lower(), "selected-country scope missing")
    require("not independent validation" in text, "cross-scale validation boundary missing")
    require("not a country ranking or resource-allocation rule" in text, "abstract use boundary missing")
    require("not country or programme scores" in text, "Figure 2 use boundary missing")
    require("handwashing and hygiene behaviour were not measured" in text, "WASH operational note missing")
    require("not confidence or identification bounds" in text, "unknown-scenario boundary missing")
    require("PubMed-centred search through 25 July 2026" in text, "bounded search scope missing")
    require("**PENDING; REQUIRED BEFORE SUBMISSION**" in text, "ethics gate missing")
    require(
        "**Authors:** Huifang Zhangᵃ, Mingwu Chenᵃ, Jiahua Panᵃ, Xuzhong Zhangᵃ, "
        "Zhenhan Liᵇ*, Haoquan Zhouᵃ†" in text,
        "confirmed author list or order missing",
    )
    require("Department of Pediatrics, The First Affiliated Hospital of USTC" in text, "USTC affiliation missing")
    require(
        "Department of Orthopedics, The Second Affiliated Hospital of Guangzhou Medical University" in text,
        "Guangzhou Medical University affiliation missing",
    )
    require("Sole journal-designated corresponding author" in text, "designated corresponding author status missing")
    require("**Co-corresponding author:** † Haoquan Zhou" in text, "co-corresponding author status missing")
    require("[FINAL AUTHOR LIST AND ORDER PENDING]" not in text, "obsolete author placeholder remains")
    require(
        "**PENDING INDIVIDUAL CRediT ROLE CONFIRMATION; AUTHOR LIST AND ORDER CONFIRMED.**" in text,
        "CRediT gate missing",
    )
    require("**PENDING AUTHOR CONFIRMATION.**" in text, "declaration gates missing")

    require("<!--ref:" not in text and "<!--anchor:" not in text, "hidden citation markers leaked")
    reference_block = text.split("### References", 1)[1].split("## Tables", 1)[0]
    reference_numbers = [int(n) for n in re.findall(r"(?m)^([0-9]+)\. ", reference_block)]
    require(reference_numbers == list(range(1, 18)), f"reference list is not contiguous 1–17: {reference_numbers}")
    cited = [int(n) for block in re.findall(r"\[([0-9,]+)\]", text.split("### References", 1)[0]) for n in block.split(",")]
    require(cited and min(cited) == 1 and max(cited) <= 17, "citation numbering outside reference range")

    forbidden_positive_claims = [
        "the double gap caused",
        "infrastructure improvement caused",
        "deaths prevented by the observed",
        "clinically diagnosed diarrhoea",
        "represents all low- and middle-income countries",
        "country performance ranking",
    ]
    lower = text.lower()
    for phrase in forbidden_positive_claims:
        require(phrase not in lower, f"forbidden positive claim detected: {phrase}")

    require(
        "Guangzhou Medical University ethics/IRB determination before submission" in pipeline["open_gates"],
        "pipeline ethics gate missing",
    )
    print("PASS_FINAL_MANUSCRIPT_INTEGRITY")


if __name__ == "__main__":
    main()
