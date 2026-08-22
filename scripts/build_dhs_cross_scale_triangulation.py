#!/usr/bin/env python3
"""Build disclosure-safe DHS/WHO/WDI cross-scale summaries."""

from __future__ import annotations

import json
from pathlib import Path

from topic_miner.dhs_cross_scale_integration import (
    build_cross_scale_triangulation,
)


def main() -> None:
    summary = build_cross_scale_triangulation(
        restricted_data_path=Path(
            "data/restricted/dhs/derived/dhs_child_harmonized.csv.gz"
        ),
        survey_estimates_path=Path(
            "reports/dhs_cross_scale/results/survey_model_estimates.csv"
        ),
        national_panel_path=Path(
            "data/processed/infectious_advanced/advanced_country_year_panel.csv"
        ),
        output_dir=Path("reports/dhs_cross_scale/cross_scale"),
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
