#!/usr/bin/env python3
"""Verify the publication-v4 figure package against the frozen analysis."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports/dhs_cross_scale/publication_v4"
FIGURES = OUTPUT / "figures"
SOURCE = OUTPUT / "source_data"
CONTRACT = OUTPUT / "figure_contract.json"
MANIFEST = OUTPUT / "figure_manifest.json"
INVENTORY = OUTPUT / "panel_inventory.json"
BUILDER = ROOT / "scripts/build_dhs_publication_figures_v4.py"
REPORT = OUTPUT / "verification.json"

STEMS = {
    "figure_1": "figure_1_study_architecture",
    "figure_2": "figure_2_survey_landscape",
    "figure_3": "figure_3_primary_association",
    "figure_4": "figure_4_robustness_diagnostics",
    "figure_5": "figure_5_cross_scale_concordance",
    "extended_data_figure_1": "extended_data_figure_1_country_profiles",
}
EXPECTED_INVENTORY = {
    "figure_1": {"formal_panels": 6, "atomic_views": 13},
    "figure_2": {"formal_panels": 4, "atomic_views": 4},
    "figure_3": {"formal_panels": 4, "atomic_views": 9},
    "figure_4": {"formal_panels": 6, "atomic_views": 12},
    "figure_5": {"formal_panels": 4, "atomic_views": 4},
    "extended_data_figure_1": {"formal_panels": 10, "atomic_views": 10},
}
EXPORT_SUFFIXES = (
    ".svg",
    ".pdf",
    ".png",
    ".tiff",
    "_reduced_preview.png",
    "_journal_183mm_preview.png",
    "_grayscale_preview.png",
    "_deuteranopia_preview.png",
    "_protanopia_preview.png",
)
LOCKED_TABLE_HASHES = {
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


def main() -> None:
    checks: list[dict[str, object]] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append(
            {"name": name, "status": "PASS" if passed else "FAIL", "detail": detail}
        )

    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))

    expected_keys = list(STEMS)
    record(
        "figure_set",
        list(contract["figures"]) == expected_keys
        and list(inventory) == expected_keys,
        "five ordered main figures plus one Extended Data figure",
    )
    record(
        "python_only_backend",
        contract["backend"] == "Python/matplotlib only"
        and manifest["backend"] == "Python/matplotlib/Pillow only",
        f"{contract['backend']}; {manifest['backend']}",
    )
    record(
        "no_new_inference",
        contract["new_inferential_analysis"] is False
        and manifest["new_inferential_analysis"] is False,
        "v4 changes presentation only and reuses frozen summaries",
    )
    record(
        "panel_inventory",
        inventory == EXPECTED_INVENTORY
        and manifest["panel_inventory"] == EXPECTED_INVENTORY,
        ", ".join(
            f"{key}={value['formal_panels']}/{value['atomic_views']}"
            for key, value in inventory.items()
        )
        + " formal/atomic",
    )

    expected_paths = {
        FIGURES / f"{stem}{suffix}"
        for stem in STEMS.values()
        for suffix in EXPORT_SUFFIXES
    }
    actual_paths = {path for path in FIGURES.iterdir() if path.is_file()}
    record(
        "complete_export_set",
        actual_paths == expected_paths and len(actual_paths) == 54,
        f"{len(actual_paths)} files; expected 54",
    )

    manifest_files = {ROOT / item["path"]: item for item in manifest["figure_files"]}
    manifest_ok = set(manifest_files) == expected_paths
    for path, item in manifest_files.items():
        manifest_ok &= (
            path.exists()
            and sha256(path) == item["sha256"]
            and path.stat().st_size == item["bytes"]
        )
    record(
        "figure_manifest_hashes",
        manifest_ok,
        f"{len(manifest_files)} figure hashes verified",
    )

    source_paths = sorted(SOURCE.glob("*.csv"))
    source_manifest = {ROOT / item["path"]: item for item in manifest["source_files"]}
    source_ok = set(source_manifest) == set(source_paths)
    for path, item in source_manifest.items():
        source_ok &= (
            path.exists()
            and sha256(path) == item["sha256"]
            and path.stat().st_size == item["bytes"]
        )
    record(
        "source_data_manifest_hashes",
        source_ok,
        f"{len(source_paths)} source-data hashes verified",
    )

    raster_ok = True
    raster_detail: list[str] = []
    for stem in STEMS.values():
        for extension in (".png", ".tiff"):
            path = FIGURES / f"{stem}{extension}"
            with Image.open(path) as image:
                dpi = tuple(float(value) for value in image.info.get("dpi", (0, 0)))
                compression = image.info.get("compression")
                raster_ok &= min(dpi) >= 599.9 and image.width >= 3900
                if extension == ".tiff":
                    raster_ok &= compression == "tiff_lzw"
                raster_detail.append(
                    f"{path.name}:{image.width}x{image.height}@{min(dpi):.1f}"
                )
    record("publication_rasters", raster_ok, "; ".join(raster_detail))

    expected_width = round(183 / 25.4 * 300)
    journal_ok = True
    journal_detail: list[str] = []
    for stem in STEMS.values():
        path = FIGURES / f"{stem}_journal_183mm_preview.png"
        with Image.open(path) as image:
            dpi = tuple(float(value) for value in image.info.get("dpi", (0, 0)))
            journal_ok &= image.width == expected_width and min(dpi) >= 299.0
            journal_detail.append(
                f"{path.name}:{image.width}x{image.height}@{min(dpi):.1f}"
            )
    record(
        "journal_size_previews",
        journal_ok,
        f"all previews are {expected_width} px wide at approximately 300 dpi; "
        + "; ".join(journal_detail),
    )

    svg_ok = True
    svg_detail: list[str] = []
    for stem in STEMS.values():
        path = FIGURES / f"{stem}.svg"
        svg = path.read_text(encoding="utf-8")
        text_count = svg.count("<text")
        image_count = svg.count("<image")
        svg_ok &= text_count > 0 and image_count == 0
        svg_detail.append(f"{path.name}:text={text_count},image={image_count}")
    record("editable_vector_svg", svg_ok, "; ".join(svg_detail))

    previews_ok = True
    for stem in STEMS.values():
        for variant in ("reduced", "grayscale", "deuteranopia", "protanopia"):
            path = FIGURES / f"{stem}_{variant}_preview.png"
            with Image.open(path) as image:
                previews_ok &= image.width > 0 and image.height > 0
                if variant == "reduced":
                    previews_ok &= max(image.size) <= 1600
    record(
        "qa_previews",
        previews_ok,
        "reduced, grayscale, deuteranopia, and protanopia previews open successfully",
    )

    builder_text = BUILDER.read_text(encoding="utf-8")
    explicit_sizes = [
        float(value)
        for value in re.findall(
            r"(?:font|label)size\s*=\s*([0-9]+(?:\.[0-9]+)?)", builder_text
        )
    ]
    minimum_size = min(explicit_sizes)
    record(
        "minimum_text_size",
        minimum_size >= 6.5,
        f"minimum explicit text size={minimum_size:.1f} pt",
    )

    v3_dir = ROOT / "reports/dhs_cross_scale/publication_v3/figures"
    compact_ok = True
    compact_detail: list[str] = []
    for stem in ("figure_2_survey_landscape", "figure_5_cross_scale_concordance"):
        with Image.open(v3_dir / f"{stem}.png") as previous, Image.open(
            FIGURES / f"{stem}.png"
        ) as current:
            previous_ratio = previous.height / previous.width
            current_ratio = current.height / current.width
            reduction = 1 - current_ratio / previous_ratio
            compact_ok &= reduction >= 0.15
            compact_detail.append(f"{stem}:{reduction:.1%} aspect-height reduction")
    record("figure_2_5_compaction", compact_ok, "; ".join(compact_detail))

    figure_4_svg = (
        FIGURES / "figure_4_robustness_diagnostics.svg"
    ).read_text(encoding="utf-8")
    qa_language_absent = all(
        phrase not in figure_4_svg
        for phrase in (
            ">PASS<",
            ">NS<",
            "Internal QA",
            "internal QA",
            "diagnostic status",
        )
    )
    record(
        "figure_4_journal_language",
        qa_language_absent
        and "BH-adjusted p" in figure_4_svg
        and "Multiplicity-adjusted secondary results" in figure_4_svg,
        "internal PASS/NS/QA language absent; reader-facing multiplicity labels retained",
    )

    forbidden_columns = {
        "latitude",
        "longitude",
        "gps",
        "cluster_id",
        "cluster_number",
        "household_id",
        "individual_id",
        "caseid",
        "respondent_id",
    }
    disclosure_safe = True
    found_forbidden: list[str] = []
    for path in source_paths:
        columns = {column.lower() for column in pd.read_csv(path, nrows=0).columns}
        overlap = columns & forbidden_columns
        if overlap:
            disclosure_safe = False
            found_forbidden.extend(
                f"{path.name}:{column}" for column in sorted(overlap)
            )
    record(
        "disclosure_safe_source_data",
        disclosure_safe,
        "no GPS, cluster, household, individual, or respondent identifiers"
        if disclosure_safe
        else ", ".join(found_forbidden),
    )

    pooled = pd.read_csv(SOURCE / "figure_3_primary_meta_summary.csv").iloc[0]
    expected_pooled = {
        "pooled_pr": 1.135098,
        "ci_low": 1.054480,
        "ci_high": 1.221879,
        "prediction_low": 0.975027,
        "prediction_high": 1.321448,
    }
    pooled_ok = all(
        np.isclose(float(pooled[key]), value, atol=5e-7)
        for key, value in expected_pooled.items()
    )
    record("primary_numeric_lock", pooled_ok, json.dumps(expected_pooled))

    correlations = pd.read_csv(SOURCE / "figure_5_cross_scale_correlations.csv")
    expected_correlations = [
        ("Infrastructure concordance", 0.844118, 16),
        ("Diarrhoea–mortality concordance", 0.691176, 16),
        ("ARI–LRI concordance", -0.148352, 13),
        ("Association–mortality concordance", -0.067857, 15),
    ]
    correlation_ok = len(correlations) == len(expected_correlations)
    for row, (label, rho, n_value) in zip(
        correlations.itertuples(index=False), expected_correlations
    ):
        correlation_ok &= (
            row.comparison == label
            and np.isclose(row.rho, rho, atol=5e-7)
            and row.n == n_value
        )
    record(
        "cross_scale_numeric_lock",
        correlation_ok,
        "rho/n = 0.844/16, 0.691/16, -0.148/13, -0.068/15",
    )

    fdr = pd.read_csv(SOURCE / "figure_4_fdr_decisions.csv")
    fdr_ok = (
        fdr["decision"].tolist() == [0, 0, 1, 0, 0]
        and fdr.loc[fdr["decision"].eq(1), "test_id"].tolist()
        == ["four_state_double_gap_vs_adequate"]
    )
    record(
        "secondary_fdr_lock",
        fdr_ok,
        "only the double-gap secondary contrast passes FDR < 0.05",
    )

    intervals = pd.read_csv(SOURCE / "figure_5_interval_concordance.csv")
    interval_ok = (
        len(intervals) == 11
        and intervals["infrastructure_direction"].value_counts().to_dict()
        == {"aligned": 11}
        and intervals["outcome_direction"].value_counts().to_dict()
        == {"aligned": 7, "mismatched": 4}
    )
    record(
        "interval_direction_lock",
        interval_ok,
        "infrastructure 11/11 aligned; outcome 7/11 aligned and 4/11 mismatched",
    )

    table_dir = ROOT / "reports/dhs_cross_scale/publication/tables"
    table_hashes_ok = True
    table_detail: list[str] = []
    for filename, expected_hash in LOCKED_TABLE_HASHES.items():
        path = table_dir / filename
        observed_hash = sha256(path) if path.exists() else "missing"
        table_hashes_ok &= observed_hash == expected_hash
        table_detail.append(f"{filename}:{observed_hash}")
    record("locked_table_hashes", table_hashes_ok, "; ".join(table_detail))

    failures = [check for check in checks if check["status"] == "FAIL"]
    report = {
        "status": "PASS" if not failures else "FAIL",
        "figure_contract": str(CONTRACT.relative_to(ROOT)),
        "figures": len(STEMS),
        "figure_files": len(actual_paths),
        "source_data_files": len(source_paths),
        "checks": checks,
    }
    REPORT.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    if failures:
        print("FAIL_PUBLICATION_V4")
        for failure in failures:
            print(f"- {failure['name']}: {failure['detail']}")
        raise SystemExit(1)
    print(
        "PASS_PUBLICATION_V4_VERIFICATION "
        f"{len(checks)} checks, {len(actual_paths)} figure files, "
        f"{len(source_paths)} source-data files"
    )


if __name__ == "__main__":
    main()
