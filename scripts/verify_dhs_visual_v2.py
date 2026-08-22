#!/usr/bin/env python3
"""Verify the publication-v2 DHS figures and the visual-v2 manuscript package."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "reports/dhs_cross_scale/publication_v2"
FIG = PUB / "figures"
SOURCE = PUB / "source_data"
STAGE5 = ROOT / "reports/ars_pipeline/stage5_finalize"
ORIGINAL_MD = STAGE5 / "manuscript_final_polished.md"
VISUAL_MD = STAGE5 / "manuscript_final_polished_visual_v2.md"
VISUAL_DOCX = STAGE5 / "WASH_Energy_Double_Gaps_Manuscript_Polished_Visual_v2.docx"
VISUAL_PDF = STAGE5 / "WASH_Energy_Double_Gaps_Manuscript_Polished_Visual_v2.pdf"
OUT = PUB / "visual_verification.json"

FIGURE_STEMS = [
    "figure_1_study_design_and_evidence_chain",
    "figure_2_association_robustness_and_diagnostics",
    "figure_3_cross_scale_screening",
]

EXPECTED_CORRELATIONS = {
    "Infrastructure gaps": (16, 0.844),
    "Diarrhoea–mortality": (16, 0.691),
    "ARI–LRI mortality": (13, -0.148),
    "PR–mortality": (15, -0.068),
}

EXPECTED_TABLE_HASHES = {
    "table_1_survey_characteristics.csv": "8774021a539c73eb6a9a760ab9c57cbf1a37f9babf706716c250bd56b1fb80b2",
    "table_2_primary_survey_estimates.csv": "8e89f14ab61245185f1062e3e56c1b6c6e3de49c582b007fbb75abda5ebbb874",
    "table_3_meta_and_sensitivity.csv": "6dd05653994165a31ff5a76737a047f1c934d7193160722d0c1056aec6e36af2",
    "table_4_interval_concordance.csv": "569ad0e07591b906913218eda7b0bc1b03c8dc78b00557ff8da24bcf4b05946b",
    "table_5_secondary_fdr.csv": "48a827e78fcda964c370f7c825ca316cf1e0097f43a88c90a4d032d34597ca08",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check(condition: bool, label: str, details: dict | None = None) -> dict:
    return {
        "check": label,
        "status": "PASS" if condition else "FAIL",
        "details": details or {},
    }


def extract_markdown_tables(text: str) -> list[str]:
    groups: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("|") and line.endswith("|"):
            current.append(line.rstrip())
        elif current:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return ["\n".join(group) for group in groups]


def narrative_numbers(text: str) -> list[str]:
    main = text.split("## Figure legends", 1)[0]
    main = re.sub(r"\(?Figure\s+\d+[a-z]?(?:–[a-z])?\)?", "", main, flags=re.I)
    return re.findall(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?%?", main)


def run() -> dict:
    results: list[dict] = []

    contract = json.loads((PUB / "figure_contract.json").read_text())
    results.append(
        check(
            contract.get("new_analysis") is False,
            "Figure contract preserves visualization-only scope",
            {"new_analysis": contract.get("new_analysis")},
        )
    )

    required = []
    for stem in FIGURE_STEMS:
        for suffix in (".pdf", ".svg", ".png", ".tiff"):
            required.append(FIG / f"{stem}{suffix}")
        for preview in (
            "_grayscale_preview.png",
            "_deuteranopia_preview.png",
            "_protanopia_preview.png",
        ):
            required.append(FIG / f"{stem}{preview}")
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    results.append(check(not missing, "All publication and accessibility figure files exist", {"missing": missing}))

    png_details = {}
    png_ok = True
    for stem in FIGURE_STEMS:
        path = FIG / f"{stem}.png"
        with Image.open(path) as image:
            width, height = image.size
            dpi = image.info.get("dpi", (0, 0))
        png_details[stem] = {"pixels": [width, height], "dpi": [round(dpi[0]), round(dpi[1])]}
        png_ok &= width >= 3000 and height >= 1800 and dpi[0] >= 590 and dpi[1] >= 590
    results.append(check(png_ok, "PNG outputs meet high-resolution thresholds", png_details))

    svg_details = {}
    svg_ok = True
    for stem in FIGURE_STEMS:
        svg = (FIG / f"{stem}.svg").read_text(errors="replace")
        has_text = "<text" in svg
        has_raster = "<image" in svg
        svg_details[stem] = {"editable_text": has_text, "contains_raster_image": has_raster}
        svg_ok &= has_text and not has_raster
    results.append(check(svg_ok, "SVG outputs retain editable text and contain no raster layer", svg_details))

    corr = pd.read_csv(SOURCE / "figure_3_cross_scale_correlations.csv")
    correlation_details = {}
    correlations_ok = True
    for outcome, (expected_n, expected_r) in EXPECTED_CORRELATIONS.items():
        row = corr.loc[corr["comparison"] == outcome].iloc[0]
        actual_n = int(row["n"])
        actual_r = float(row["rho"])
        passed = actual_n == expected_n and round(actual_r, 3) == expected_r
        correlations_ok &= passed
        correlation_details[outcome] = {
            "n": actual_n,
            "r": actual_r,
            "expected_display": {"n": expected_n, "r": expected_r},
            "status": "PASS" if passed else "FAIL",
        }
    results.append(check(correlations_ok, "Figure 3 correlations reproduce manuscript-reported values", correlation_details))

    table_details = {}
    tables_ok = True
    source_table_dir = ROOT / "reports/dhs_cross_scale/publication/tables"
    for name, expected_hash in EXPECTED_TABLE_HASHES.items():
        path = source_table_dir / name
        actual_hash = sha256(path)
        passed = actual_hash == expected_hash
        tables_ok &= passed
        table_details[name] = {"sha256": actual_hash, "status": "PASS" if passed else "FAIL"}
    results.append(check(tables_ok, "Locked analysis tables remain byte-identical", table_details))

    original = ORIGINAL_MD.read_text()
    visual = VISUAL_MD.read_text()
    author_original = original.split("\n\n", 3)[:3]
    author_visual = visual.split("\n\n", 3)[:3]
    results.append(check(author_original == author_visual, "Author and affiliation block is unchanged"))

    original_refs = original.split("## References", 1)[1].split("## Tables", 1)[0]
    visual_refs = visual.split("## References", 1)[1].split("## Tables", 1)[0]
    results.append(check(original_refs == visual_refs, "Reference list is unchanged"))

    original_tables = extract_markdown_tables(original)
    visual_tables = extract_markdown_tables(visual)
    results.append(
        check(
            original_tables == visual_tables,
            "All manuscript tables are unchanged",
            {"table_count": len(visual_tables)},
        )
    )

    original_numbers = narrative_numbers(original)
    visual_numbers = narrative_numbers(visual)
    results.append(
        check(
            original_numbers == visual_numbers,
            "Narrative numeric inventory is unchanged outside figure legends",
            {"numeric_token_count": len(visual_numbers)},
        )
    )

    noncausal_terms = [
        "associational or descriptive",
        "not a universal or causal effect",
        "does not establish",
        "cannot convert the study into a causal design",
        "cannot support prevented-death estimates",
    ]
    retained = {term: term.lower() in visual.lower() for term in noncausal_terms}
    results.append(check(all(retained.values()), "Noncausal interpretation safeguards are retained", retained))

    results.append(
        check(
            visual.count("**Figure 1.") == 1
            and visual.count("**Figure 2.") == 1
            and visual.count("**Figure 3.") == 1,
            "Manuscript contains exactly three numbered figure legends",
        )
    )

    results.append(check(VISUAL_DOCX.exists() and VISUAL_PDF.exists(), "DOCX and synchronized PDF exist"))

    page_info = subprocess.run(
        ["pdfinfo", str(VISUAL_PDF)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    page_match = re.search(r"^Pages:\s+(\d+)", page_info, flags=re.M)
    pages = int(page_match.group(1)) if page_match else None
    results.append(check(pages == 24, "Rendered manuscript PDF has expected page count", {"pages": pages}))

    with zipfile.ZipFile(VISUAL_DOCX) as archive:
        media = [name for name in archive.namelist() if name.startswith("word/media/")]
        document_xml = archive.read("word/document.xml").decode("utf-8", errors="replace")
    results.append(
        check(
            len(media) == 3 and document_xml.count("<wp:inline") == 3,
            "DOCX embeds exactly three inline figures",
            {"media_files": media, "inline_drawing_count": document_xml.count("<wp:inline")},
        )
    )

    status = "PASS" if all(item["status"] == "PASS" for item in results) else "FAIL"
    payload = {
        "artifact": "DHS publication-v2 visual package",
        "status": status,
        "checks": results,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["status"] == "PASS" else 1)
