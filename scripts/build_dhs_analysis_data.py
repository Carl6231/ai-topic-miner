#!/usr/bin/env python3
"""Build the frozen, local-only DHS child analysis dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from topic_miner.dhs_analysis_data import build_dhs_analysis_data


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dhs_cross_scale.yml"),
    )
    parser.add_argument(
        "--dhs-root",
        type=Path,
        default=Path("data/restricted/dhs"),
    )
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=Path("reports/dhs_cross_scale/analytic_lock"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest = build_dhs_analysis_data(
        config_path=args.config,
        dta_inventory_path=(
            args.dhs_root / "manifests/survey_stata_dta_inventory.csv"
        ),
        restricted_output_path=(
            args.dhs_root / "derived/dhs_child_harmonized.csv.gz"
        ),
        report_dir=args.report_dir,
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
