from __future__ import annotations

import pandas as pd

from topic_miner.public_source_registry import decide_routes, summarize_coverage


def _registry() -> pd.DataFrame:
    rows = []
    for source_id, strategy in [
        ("dhs_surveys", "dhs_api"),
        ("mics_surveys", "probe_only"),
        ("esmap_mtf", "worldbank_mtf_api"),
        ("chirps_v3", "chirps_spatial_potential"),
        ("era5_land", "global_spatial_potential"),
        ("glaas_2024_25", "glaas_xlsx"),
        ("wuenic_dpt3", "worldbank_indicator"),
        ("wuenic_hib3", "worldbank_indicator"),
        ("jme_stunting", "worldbank_indicator"),
        ("jme_wasting", "worldbank_indicator"),
        ("ghed_spending", "worldbank_indicator"),
    ]:
        rows.append(
            {
                "source_id": source_id,
                "family": "test",
                "scientific_role": "test",
                "access_class": "test",
                "license_status": "test",
                "coverage_strategy": strategy,
            }
        )
    return pd.DataFrame(rows)


def _coverage(source_id: str, countries: list[str], years: list[int]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source_id": source_id,
                "country_code": country,
                "year": year,
                "coverage_evidence": "test",
                "temporal_type": "test",
                "coverage_precision": "test",
            }
            for country in countries
            for year in years
        ]
    )


def test_coverage_summary_distinguishes_country_and_country_year_overlap() -> None:
    universe = pd.DataFrame(
        [(country, year) for country in ["AAA", "BBB"] for year in [2000, 2001]],
        columns=["country_code", "year"],
    )
    registry = _registry()
    coverage = pd.concat(
        [
            _coverage("dhs_surveys", ["AAA", "BBB"], [2000]),
            _coverage("esmap_mtf", ["AAA"], [2001]),
            _coverage("chirps_v3", ["AAA", "BBB"], [2000, 2001]),
            _coverage("era5_land", ["AAA", "BBB"], [2000, 2001]),
            _coverage("glaas_2024_25", ["AAA", "BBB"], [2024]),
        ],
        ignore_index=True,
    )

    summary, pairwise, matrix = summarize_coverage(registry, coverage, universe)
    by_source = summary.set_index("source_id")

    assert by_source.loc["dhs_surveys", "ghe_country_overlap"] == 2
    assert by_source.loc["dhs_surveys", "ghe_country_year_overlap"] == 2
    assert by_source.loc["glaas_2024_25", "ghe_country_overlap"] == 2
    assert by_source.loc["glaas_2024_25", "ghe_country_year_overlap"] == 0
    assert len(pairwise) == len(registry) ** 2
    assert matrix.set_index("country_code").loc["AAA", "chirps_v3"] == 2


def test_route_decisions_preserve_microdata_and_climate_gates() -> None:
    summary = pd.DataFrame(
        [
            {"source_id": "dhs_surveys", "ghe_countries_with_temporal_overlap": 73},
            {"source_id": "esmap_mtf", "ghe_countries_with_temporal_overlap": 8},
            {"source_id": "chirps_v3", "ghe_country_overlap_fraction": 0.95},
            {"source_id": "era5_land", "ghe_country_overlap_fraction": 1.0},
        ]
    )
    pilot = pd.DataFrame({"metadata_join_ready": [True, False, True]})
    rules = {
        "minimum_country_overlap_for_microdata_application": 30,
        "minimum_public_mtf_countries_for_pilot": 5,
        "minimum_country_fraction_for_spatial_potential": 0.75,
    }

    decisions = decide_routes(summary, pilot, rules).set_index("route")

    assert decisions.loc[
        "DHS/MICS cross-scale microvalidation", "decision"
    ].startswith("APPLY_DHS_NOW")
    assert decisions.loc[
        "MTF energy-service-quality calibration", "decision"
    ].startswith("DOWNLOAD_PUBLIC_MTF_PILOT")
    assert decisions.loc["Climate-shock extension", "decision"].startswith("DEFER_CLIMATE")
    assert "no approved" in decisions.loc[
        "Climate-shock extension", "blocking_condition"
    ].lower()
