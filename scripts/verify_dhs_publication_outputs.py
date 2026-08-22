#!/usr/bin/env python3
"""Verify disclosure-safe DHS publication figures, tables, and provenance."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
from PIL import Image


PUBLICATION = Path("reports/dhs_cross_scale/publication")
MANIFEST = PUBLICATION / "publication_output_manifest.json"
BASELINE_TABLES = Path(
    "reports/dhs_cross_scale/visual_optimization_v2/baseline/tables"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    require(
        manifest["status"] == "PASS_PUBLICATION_OUTPUT_BUILD",
        "publication build manifest did not pass",
    )
    require(
        manifest.get("visual_design_version") == "visual_only_v2",
        "publication build is not the visual-only v2 design",
    )
    require(
        manifest.get("visual_invariants", {}).get("analysis_recomputed") is False
        and manifest.get("visual_invariants", {}).get("effect_estimates_changed")
        is False,
        "visual-only analysis invariants are missing",
    )

    for input_path, expected_hash in manifest["inputs"].items():
        path = Path(input_path)
        require(path.exists(), f"missing publication input: {path}")
        require(sha256(path) == expected_hash, f"stale input hash: {path}")

    figure_records = {Path(item["path"]).name: item for item in manifest["figures"]}
    expected_figure_names = {
        f"figure_{number}_{stem}.{suffix}"
        for number, stem in [
            (1, "forest_and_sensitivity"),
            (2, "cross_scale_triangulation"),
        ]
        for suffix in ["pdf", "png"]
    } | {
        f"figure_{number}_{stem}_{preview}_preview.png"
        for number, stem in [
            (1, "forest_and_sensitivity"),
            (2, "cross_scale_triangulation"),
        ]
        for preview in ["grayscale", "deuteranopia", "protanopia"]
    }
    require(
        set(figure_records) == expected_figure_names,
        "unexpected publication figure inventory",
    )
    for name, record in figure_records.items():
        path = Path(record["path"])
        require(path.exists(), f"missing figure: {path}")
        require(path.stat().st_size == record["bytes"], f"size drift: {path}")
        require(sha256(path) == record["sha256"], f"hash drift: {path}")
        require(path.stat().st_size > 20_000, f"implausibly small figure: {path}")
        if path.suffix == ".png":
            with Image.open(path) as image:
                width, height = image.size
                require(width >= 2000 and height >= 1500, f"low-resolution PNG: {path}")
                if "_grayscale_preview" in name:
                    require(image.mode == "L", f"preview is not grayscale: {path}")
                elif "_preview" in name:
                    require(
                        image.mode == "RGB",
                        f"color-vision preview is not RGB: {path}",
                    )

    table_records = {
        Path(item["path"]).name: item
        for item in manifest["tables"]
    }
    tables = {
        name: pd.read_csv(item["path"])
        for name, item in table_records.items()
    }
    expected_rows = {
        "table_1_survey_characteristics.csv": 16,
        "table_2_primary_survey_estimates.csv": 15,
        "table_3_meta_and_sensitivity.csv": 14,
        "table_4_interval_concordance.csv": 11,
        "table_5_secondary_fdr.csv": 5,
    }
    require(set(tables) == set(expected_rows), "unexpected publication table inventory")
    for name, expected in expected_rows.items():
        require(len(tables[name]) == expected, f"row-count mismatch: {name}")
        baseline = BASELINE_TABLES / name
        require(baseline.exists(), f"missing visual-only baseline table: {baseline}")
        require(
            sha256(Path(table_records[name]["path"])) == sha256(baseline),
            f"visual-only build changed table data: {name}",
        )

    table2 = tables["table_2_primary_survey_estimates.csv"]
    require(int(table2["n"].sum()) == 109_456, "primary model n does not match lock")
    require(table2["survey_id"].nunique() == 15, "primary survey IDs are not unique")
    require(
        ((table2["ci_low"] > 0) & (table2["ci_low"] <= table2["pr"])).all()
        and ((table2["ci_high"] >= table2["pr"])).all(),
        "primary confidence intervals are invalid",
    )

    table3 = tables["table_3_meta_and_sensitivity.csv"]
    primary = table3.loc[
        table3["model_id"].eq("primary_strict_v022")
        & table3["method"].eq("REML")
    ]
    require(len(primary) == 1, "primary REML row is not unique")
    primary = primary.iloc[0]
    require(1.13 < primary["pooled_pr"] < 1.14, "primary pooled PR drifted")
    require(
        primary["prediction_low"] < 1 < primary["prediction_high"],
        "primary prediction interval should include the null",
    )

    table5 = tables["table_5_secondary_fdr.csv"]
    require(
        {
            "test_id",
            "family",
            "p_value",
            "p_fdr",
            "k",
            "pooled_pr",
            "ci_low",
            "ci_high",
        }.issubset(table5.columns),
        "secondary table lacks estimate or multiplicity columns",
    )
    four_state = table5.loc[
        table5["test_id"].str.startswith("four_state_")
    ]
    require(
        len(four_state) == 3
        and four_state[
            ["k", "pooled_pr", "ci_low", "ci_high"]
        ].notna().all().all(),
        "four-state secondary estimates are incomplete",
    )

    forbidden = {
        "caseid",
        "child_id",
        "household_id",
        "cluster_id",
        "latitude",
        "longitude",
    }
    for name, table in tables.items():
        require(
            forbidden.isdisjoint(set(table.columns)),
            f"row-level identifier leaked into {name}",
        )

    captions = Path(manifest["captions"]["path"])
    require(sha256(captions) == manifest["captions"]["sha256"], "caption hash drift")
    caption_text = captions.read_text(encoding="utf-8")
    require(
        "associations, not intervention effects" in caption_text
        and "do not test ecological or causal effects" in caption_text,
        "non-causal caption boundary is missing",
    )

    result = {
        "status": "PASS_PUBLICATION_OUTPUT_VERIFICATION",
        "publication_manifest_sha256": sha256(MANIFEST),
        "figure_count": len(figure_records),
        "table_count": len(tables),
        "primary_complete_case_n": int(table2["n"].sum()),
        "primary_pooled_pr": float(primary["pooled_pr"]),
        "primary_prediction_interval_includes_null": True,
        "row_level_identifier_check": "PASS",
        "visual_only_table_identity_check": "PASS",
        "accessibility_preview_check": "PASS",
        "visual_review_required": True,
        "visual_review_note": (
            "Color and grayscale PNGs require direct human or model inspection; "
            "this verifier checks inventory, resolution, provenance, and statistics."
        ),
    }
    output = PUBLICATION / "publication_output_verification.json"
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
