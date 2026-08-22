#!/usr/bin/env python3
"""Run the locked Phase 2 literature search and metadata verification."""

from __future__ import annotations

import json
from pathlib import Path

from topic_miner.dhs_literature import run_phase2_search


OUTPUT = Path(
    "reports/ars_pipeline/stage1_research/phase2_investigation"
)
SEARCH_DATE = "2026-07-25"
QUERIES = {
    "Q1_DHS_WASH_DIARRHOEA": (
        '(child OR children) AND (diarrhea OR diarrhoea) AND '
        '("Demographic and Health Survey" OR DHS) AND '
        "(water OR sanitation OR WASH)"
    ),
    "Q2_DHS_ENERGY_INFECTION": (
        '(child OR children) AND ("Demographic and Health Survey" OR DHS) AND '
        '("cooking fuel" OR "household air pollution" OR "energy poverty") '
        "AND (diarrhea OR diarrhoea OR respiratory OR ARI)"
    ),
    "Q3_COMPOUND_INFRASTRUCTURE": (
        "(child OR children) AND (diarrhea OR diarrhoea OR respiratory OR ARI) "
        'AND (water OR sanitation OR WASH) AND ("cooking fuel" OR electricity '
        'OR "energy poverty")'
    ),
    "Q4_CROSS_SCALE": (
        '("Demographic and Health Survey" OR DHS) AND '
        '("Global Health Estimates" OR "cause-specific mortality" OR '
        '"child mortality") AND '
        '(WASH OR water OR sanitation OR "cooking fuel")'
    ),
}

# Curated after title/abstract screening. Order is stable and thematic rather
# than a relevance ranking.
SELECTED_PMIDS = [
    "25430739",
    "37167213",
    "24865679",
    "21724576",
    "38333537",
    "33546363",
    "41490998",
    "35682268",
    "28725085",
    "40922935",
    "34985305",
    "25388626",
    "35387807",
    "32797105",
    "40427827",
    "28615269",
    "17911149",
    "29396219",
    "29143638",
    "41093740",
    "36113526",
    "37387288",
    "39598291",
    "23582613",
]


def main() -> None:
    result = run_phase2_search(
        output_dir=OUTPUT,
        search_date=SEARCH_DATE,
        queries=QUERIES,
        selected_pmids=SELECTED_PMIDS,
        user_agent=(
            "ai-topic-miner-dhs-phase2/1.0 "
            "(mailto:lizhenhan20@gmail.com)"
        ),
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

