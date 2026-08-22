#!/usr/bin/env python3
"""Verify the submission-focused DHS manuscript and publication-v4 figures."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "reports/ars_pipeline/stage5_finalize"
PUBLICATION = ROOT / "reports/dhs_cross_scale/publication_v4"
BASELINE_MD = STAGE / "manuscript_final_polished_visual_v3.md"
FINAL_MD = STAGE / "manuscript_final_submission_visual_v4.md"
FINAL_DOCX = STAGE / "WASH_Energy_Double_Gaps_Manuscript_Submission_Visual_v4.docx"
RENDER_DIR = STAGE / "rendered_submission_visual_v4"
FINAL_PDF = (
    RENDER_DIR / "WASH_Energy_Double_Gaps_Manuscript_Submission_Visual_v4.pdf"
)
A11Y_REPORT = (
    STAGE / "WASH_Energy_Double_Gaps_Manuscript_Submission_Visual_v4_a11y.json"
)
VISUAL_QA_REPORT = PUBLICATION / "visual_qa_report.md"
OUT = STAGE / "visual_v4_integrity.json"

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


def words(text: str) -> int:
    return len(re.findall(r"\b[\w]+(?:[–-][\w]+)*\b", text))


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
    baseline_main = section(baseline, "## Abstract", "## Declarations")
    final_main = section(final, "## Abstract", "## Declarations")

    record(
        "author_block_unchanged",
        baseline.split("## Abstract", 1)[0] == final.split("## Abstract", 1)[0],
        "title, author order, affiliations, and correspondence block match visual-v3",
    )
    record(
        "declarations_unchanged",
        section(baseline, "## Declarations", "### References")
        == section(final, "## Declarations", "### References"),
        "ethics, data availability, funding, interests, CRediT, and AI declarations are byte-identical to visual-v3",
    )
    record(
        "references_unchanged",
        section(baseline, "### References", "## Tables")
        == section(final, "### References", "## Tables"),
        "reference list is byte-identical to visual-v3",
    )
    record(
        "tables_unchanged",
        section(baseline, "## Tables", "## Figure legends")
        == section(final, "## Tables", "## Figure legends"),
        "all five manuscript tables are byte-identical to visual-v3",
    )

    baseline_words = words(baseline_main)
    final_words = words(final_main)
    reduction = 1 - final_words / baseline_words
    record(
        "main_text_compression",
        0.15 <= reduction <= 0.20,
        {
            "baseline_words": baseline_words,
            "final_words": final_words,
            "reduction_percent": round(reduction * 100, 1),
        },
    )

    cited: set[int] = set()
    for group in re.findall(r"\[([0-9,]+)\]", final_main):
        cited.update(int(value) for value in group.split(","))
    record(
        "citation_set",
        cited == set(range(1, 18)),
        {"citations": sorted(cited)},
    )

    locked_tokens = [
        "109,456",
        "1.135",
        "1.054–1.222",
        "0.975–1.321",
        "1.327",
        "1.179–1.494",
        "0.979",
        "0.808–1.188",
        "0.991",
        "0.973–1.010",
        "rho 0.844",
        "rho 0.691",
        "rho -0.148",
        "rho -0.068",
        "11 of 11",
        "mismatched in four",
    ]
    missing_locked = [token for token in locked_tokens if token not in final]
    record(
        "locked_results_preserved",
        not missing_locked,
        {"missing": missing_locked},
    )

    stale_patterns = [r"Figure 2[ef]", r"Figure 3[ef]", r"Figure 5[efg]"]
    stale = [pattern for pattern in stale_patterns if re.search(pattern, final_main)]
    legend_block = section(final, "## Figure legends", "<!--protected-hedges:")
    main_legends = re.findall(r"^\*\*Figure ([1-5])\.", legend_block, flags=re.M)
    extended_legends = re.findall(
        r"^\*\*Extended Data Figure 1\.", legend_block, flags=re.M
    )
    figure_4_legend = section(
        legend_block,
        "**Figure 4.",
        "**Figure 5.",
    )
    record(
        "figure_architecture_and_legend_language",
        not stale
        and main_legends == ["1", "2", "3", "4", "5"]
        and len(extended_legends) == 1
        and not re.search(r"\b(?:PASS|NS|QA)\b", figure_4_legend),
        {
            "stale_panel_references": stale,
            "main_legends": main_legends,
            "extended_data_legends": len(extended_legends),
            "figure_4_internal_qa_terms": re.findall(
                r"\b(?:PASS|NS|QA)\b", figure_4_legend
            ),
        },
    )

    safeguards = {
        "noncausal": "not a universal or causal effect" in final,
        "no_ranking": "not for ranking or resource allocation" in final
        and "not ranking or allocation" in final,
        "no_microdata_or_gps": "no microdata or GPS coordinates were exported"
        in final,
        "ethics_gate": "PENDING; REQUIRED BEFORE SUBMISSION" in final,
        "funding_gate": final.count("**PENDING AUTHOR CONFIRMATION.**") == 2,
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
        and len(figure_verification["checks"]) == 20
        and all(item["status"] == "PASS" for item in figure_verification["checks"])
        and figure_verification["figure_files"] == 54
        and figure_verification["source_data_files"] == 17,
        {
            "checks": len(figure_verification["checks"]),
            "figure_files": figure_verification["figure_files"],
            "source_data_files": figure_verification["source_data_files"],
        },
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
    rendered_pages = sorted(RENDER_DIR.glob("page-*.png"))
    record(
        "rendered_pdf_and_page_set",
        pages == 32
        and len(rendered_pages) == 32
        and page_size.startswith("612 x 792 pts"),
        {
            "pdf_pages": pages,
            "rendered_png_pages": len(rendered_pages),
            "page_size": page_size,
        },
    )

    a11y = json.loads(A11Y_REPORT.read_text(encoding="utf-8"))
    record(
        "accessibility_audit",
        a11y["counts"] == {"high": 0, "medium": 0, "low": 0}
        and not a11y["findings"],
        a11y["counts"],
    )

    visual_qa = VISUAL_QA_REPORT.read_text(encoding="utf-8")
    manual_audit_tokens = [
        "6/6 journal-size previews",
        "32/32 rendered manuscript pages",
        "Figure 3",
        "grayscale",
        "deuteranopia",
        "No clipping",
    ]
    visual_qa_folded = visual_qa.casefold()
    missing_qa = [
        token for token in manual_audit_tokens if token.casefold() not in visual_qa_folded
    ]
    record(
        "manual_visual_audit_record",
        not missing_qa,
        {"missing": missing_qa},
    )

    status = "PASS" if all(item["status"] == "PASS" for item in checks) else "FAIL"
    report = {
        "artifact": "DHS submission visual-v4 manuscript and figure package",
        "status": status,
        "checks": checks,
    }
    OUT.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"{status}_VISUAL_V4_INTEGRITY {len(checks)} checks")
    raise SystemExit(0 if status == "PASS" else 1)


if __name__ == "__main__":
    main()
