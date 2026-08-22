#!/usr/bin/env python3
"""Extract authorized DHS Stata files and create a metadata-only audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from topic_miner.dhs_microdata import prepare_dhs_microdata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dhs-root",
        type=Path,
        default=Path("data/restricted/dhs"),
        help="Restricted local DHS directory",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = args.dhs_root.resolve()
    audit = prepare_dhs_microdata(
        manifest_path=root / "manifests/survey_stata_inventory.csv",
        zip_dir=root / "raw/survey_stata/zips",
        extracted_dir=root / "raw/survey_stata/extracted",
        manifest_dir=root / "manifests",
        audit_path=root / "audit/survey_stata_extraction_schema_audit.json",
        expected_file_types={"BR", "HR", "IR", "KR", "PR"},
    )
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
