#!/usr/bin/env python3
"""Verify that language polishing preserved the locked scientific content."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "reports/ars_pipeline/stage5_finalize"
ORIGINAL = STAGE / "manuscript_final_canonical.md"
POLISHED = STAGE / "manuscript_final_polished.md"

EXPECTED_HASHES = {
    ROOT / "reports/dhs_cross_scale/publication/tables/table_1_survey_characteristics.csv":
        "8774021a539c73eb6a9a760ab9c57cbf1a37f9babf706716c250bd56b1fb80b2",
    ROOT / "reports/dhs_cross_scale/publication/tables/table_2_primary_survey_estimates.csv":
        "8e89f14ab61245185f1062e3e56c1b6c6e3de49c582b007fbb75abda5ebbb874",
    ROOT / "reports/dhs_cross_scale/publication/tables/table_3_meta_and_sensitivity.csv":
        "6dd05653994165a31ff5a76737a047f1c934d7193160722d0c1056aec6e36af2",
    ROOT / "reports/dhs_cross_scale/publication/tables/table_4_interval_concordance.csv":
        "569ad0e07591b906913218eda7b0bc1b03c8dc78b00557ff8da24bcf4b05946b",
    ROOT / "reports/dhs_cross_scale/publication/tables/table_5_secondary_fdr.csv":
        "48a827e78fcda964c370f7c825ca316cf1e0097f43a88c90a4d032d34597ca08",
    ROOT / "reports/dhs_cross_scale/publication/figures/figure_1_forest_and_sensitivity.pdf":
        "bfa3865d492d0d12944f1694438e197257c3db6c47d8da51d65d3a7575ec7ded",
    ROOT / "reports/dhs_cross_scale/publication/figures/figure_2_cross_scale_triangulation.pdf":
        "5ab3e329e540da20603d0817241883860183344eb18c9605ed3a96c69459543b",
}


def between(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def numeric_inventory(text: str) -> Counter[str]:
    values: list[str] = []
    pattern = r"(?<![A-Za-z])\d+(?:,\d{3})*(?:\.\d+)?(?:–\d+(?:\.\d+)?)?\+?"
    for token in re.findall(pattern, text):
        values.extend(token.split("–"))
    return Counter(values)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition: bool, label: str) -> None:
    if not condition:
        raise AssertionError(label)
    print(f"PASS\t{label}")


def main() -> None:
    original = ORIGINAL.read_text(encoding="utf-8")
    polished = POLISHED.read_text(encoding="utf-8")

    original_authors = between(original, "\n", "\n## Abstract")
    polished_authors = between(polished, "\n", "\n## Abstract")
    check(original_authors == polished_authors, "author and affiliation block unchanged")

    original_references = between(original, "### References", "## Tables")
    polished_references = between(polished, "### References", "## Tables")
    check(original_references == polished_references, "reference list unchanged")

    original_tables = between(original, "## Tables", "## Figure legends")
    polished_tables = between(polished, "## Tables", "## Figure legends")
    check(original_tables == polished_tables, "publication tables unchanged")

    original_headings = [
        line for line in original.splitlines() if line.startswith("##")
    ]
    polished_headings = [
        line for line in polished.splitlines() if line.startswith("##")
    ]
    check(original_headings == polished_headings, "section structure unchanged")

    original_core = between(original, "## Abstract", "### References")
    polished_core = between(polished, "## Abstract", "### References")
    check(
        numeric_inventory(original_core) == numeric_inventory(polished_core),
        "narrative numerical inventory unchanged",
    )
    check(
        Counter(re.findall(r"\[[0-9,]+\]", original_core))
        == Counter(re.findall(r"\[[0-9,]+\]", polished_core)),
        "in-text citation inventory unchanged",
    )

    title = polished.splitlines()[0][2:]
    check(len(title) <= 75, "title is at most 75 characters")

    abstract = between(polished, "## Abstract", "**Keywords:**")
    abstract = re.sub(r"\*\*[^*]+:\*\*", "", abstract)
    abstract_words = re.findall(r"\b[\w–-]+\b", abstract)
    check(len(abstract_words) <= 250, "abstract is at most 250 words")

    prose_before_references = polished.split("### References", 1)[0]
    check("—" not in prose_before_references, "no em-dash prose punctuation")
    check(
        "not a universal or causal effect" in polished,
        "non-causal interpretation retained",
    )
    check(
        "PENDING; REQUIRED BEFORE SUBMISSION" in polished,
        "ethics submission gate retained",
    )
    check(
        "**PENDING AUTHOR CONFIRMATION.**" in polished,
        "author-owned declarations retained",
    )
    check(
        "**PENDING INDIVIDUAL CRediT ROLE CONFIRMATION; AUTHOR LIST AND ORDER CONFIRMED.**"
        in polished,
        "CRediT checkpoint retained",
    )
    check(
        "<!--protected-hedges:" in polished,
        "protected hedge record retained",
    )

    for path, expected in EXPECTED_HASHES.items():
        check(sha256(path) == expected, f"locked artifact unchanged: {path.name}")

    print("PASS_POLISHED_MANUSCRIPT_INTEGRITY")


if __name__ == "__main__":
    main()
