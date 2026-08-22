#!/usr/bin/env python3
"""Verify the final publication-v3 manuscript and embedded figure package."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import zipfile
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "reports/ars_pipeline/stage5_finalize"
PUBLICATION = ROOT / "reports/dhs_cross_scale/publication_v3"
BASELINE_MD = STAGE / "manuscript_final_polished_visual_v2.md"
FINAL_MD = STAGE / "manuscript_final_polished_visual_v3.md"
FINAL_DOCX = STAGE / "WASH_Energy_Double_Gaps_Manuscript_Polished_Visual_v3.docx"
FINAL_PDF = STAGE / "WASH_Energy_Double_Gaps_Manuscript_Polished_Visual_v3.pdf"
A11Y_REPORT = STAGE / "WASH_Energy_Double_Gaps_Manuscript_Polished_Visual_v3_a11y.json"
OUT = STAGE / "visual_v3_integrity.json"

FIGURE_FILES = [
    "figure_1_study_architecture.png",
    "figure_2_survey_landscape.png",
    "figure_3_primary_association.png",
    "figure_4_robustness_diagnostics.png",
    "figure_5_cross_scale_concordance.png",
    "extended_data_figure_1_country_profiles.png",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def section(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def narrative_numbers(text: str) -> Counter[str]:
    narrative = section(text, "## Abstract", "## Figure legends")
    narrative = re.sub(
        r"(?:Extended Data )?Figure\s+\d+(?:[a-z](?:[–-][a-z])?(?:,[a-z])*)?",
        "FIGREF",
        narrative,
    )
    return Counter(
        re.findall(r"(?<![A-Za-z])[-+]?\d+(?:,\d{3})*(?:\.\d+)?%?", narrative)
    )


def main() -> None:
    checks: list[dict[str, object]] = []

    def record(name: str, passed: bool, detail: object) -> None:
        checks.append(
            {
                "name": name,
                "status": "PASS" if passed else "FAIL",
                "detail": detail,
            }
        )

    baseline = BASELINE_MD.read_text(encoding="utf-8")
    final = FINAL_MD.read_text(encoding="utf-8")

    record(
        "author_block_unchanged",
        baseline.split("## Abstract", 1)[0] == final.split("## Abstract", 1)[0],
        "title, author order, affiliations, and correspondence block match visual-v2",
    )
    record(
        "references_unchanged",
        section(baseline, "### References", "## Tables")
        == section(final, "### References", "## Tables"),
        "reference list is byte-identical to visual-v2",
    )
    record(
        "tables_unchanged",
        section(baseline, "## Tables", "## Figure legends")
        == section(final, "## Tables", "## Figure legends"),
        "all five manuscript tables are byte-identical to visual-v2",
    )
    record(
        "narrative_numeric_inventory",
        narrative_numbers(baseline) == narrative_numbers(final),
        f"{sum(narrative_numbers(final).values())} non-figure-reference numeric tokens preserved",
    )
    record(
        "citation_inventory",
        Counter(re.findall(r"\[[0-9,]+\]", baseline))
        == Counter(re.findall(r"\[[0-9,]+\]", final)),
        "in-text citation inventory is unchanged",
    )

    legend_block = section(final, "## Figure legends", "<!--protected-hedges:")
    main_legends = re.findall(r"^\*\*Figure ([1-5])\.", legend_block, flags=re.M)
    extended_legends = re.findall(
        r"^\*\*Extended Data Figure 1\.", legend_block, flags=re.M
    )
    record(
        "legend_inventory",
        main_legends == ["1", "2", "3", "4", "5"] and len(extended_legends) == 1,
        "five ordered main-figure legends and one Extended Data legend",
    )

    safeguards = {
        "noncausal": "not a universal or causal effect" in final,
        "no_ranking": "must not be used to rank countries or programmes" in final,
        "no_microdata_or_gps": "no microdata or GPS coordinates were exported" in final,
        "ethics_gate": "PENDING; REQUIRED BEFORE SUBMISSION" in final,
        "funding_gate": "**PENDING AUTHOR CONFIRMATION.**" in final,
        "credit_gate": (
            "**PENDING INDIVIDUAL CRediT ROLE CONFIRMATION; "
            "AUTHOR LIST AND ORDER CONFIRMED.**"
        )
        in final,
    }
    record("interpretation_and_submission_gates", all(safeguards.values()), safeguards)

    figure_verification = json.loads(
        (PUBLICATION / "verification.json").read_text(encoding="utf-8")
    )
    record(
        "figure_package_verification",
        figure_verification["status"] == "PASS"
        and len(figure_verification["checks"]) == 18
        and all(item["status"] == "PASS" for item in figure_verification["checks"]),
        "18/18 publication-v3 figure checks pass",
    )

    with zipfile.ZipFile(FINAL_DOCX) as archive:
        media = sorted(
            name
            for name in archive.namelist()
            if name.startswith("word/media/") and not name.endswith("/")
        )
        document_xml = archive.read("word/document.xml").decode(
            "utf-8", errors="replace"
        )
        embedded_hashes = {
            Path(name).name: sha256_bytes(archive.read(name)) for name in media
        }

    descriptions = re.findall(r"<wp:docPr\b[^>]*\bdescr=\"([^\"]+)\"", document_xml)
    record(
        "docx_image_structure",
        len(media) == 6
        and document_xml.count("<wp:inline") == 6
        and document_xml.count("<wp:anchor") == 0
        and len(descriptions) == 6
        and all(value.strip() for value in descriptions),
        {
            "media": len(media),
            "inline": document_xml.count("<wp:inline"),
            "floating": document_xml.count("<wp:anchor"),
            "alt_text": len(descriptions),
        },
    )

    source_hashes = {
        filename: sha256_bytes((PUBLICATION / "figures" / filename).read_bytes())
        for filename in FIGURE_FILES
    }
    embedded_match = all(
        embedded_hashes.get(f"image{index}.png") == source_hashes[filename]
        for index, filename in enumerate(FIGURE_FILES, start=1)
    )
    record(
        "embedded_figures_match_sources",
        embedded_match,
        "all six DOCX images are byte-identical to the final 600-dpi PNG files",
    )

    page_info = subprocess.run(
        ["pdfinfo", str(FINAL_PDF)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    pages_match = re.search(r"^Pages:\s+(\d+)", page_info, flags=re.M)
    size_match = re.search(r"^Page size:\s+(.+)$", page_info, flags=re.M)
    pages = int(pages_match.group(1)) if pages_match else None
    page_size = size_match.group(1).strip() if size_match else ""
    record(
        "rendered_pdf",
        pages == 34 and page_size.startswith("612 x 792 pts"),
        {"pages": pages, "page_size": page_size},
    )

    a11y = json.loads(A11Y_REPORT.read_text(encoding="utf-8"))
    record(
        "accessibility_audit",
        a11y["counts"] == {"high": 0, "medium": 0, "low": 0}
        and not a11y["findings"],
        a11y["counts"],
    )

    status = "PASS" if all(item["status"] == "PASS" for item in checks) else "FAIL"
    report = {
        "artifact": "DHS publication-v3 manuscript and figure package",
        "status": status,
        "checks": checks,
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{status}_VISUAL_V3_INTEGRITY {len(checks)} checks")
    raise SystemExit(0 if status == "PASS" else 1)


if __name__ == "__main__":
    main()
