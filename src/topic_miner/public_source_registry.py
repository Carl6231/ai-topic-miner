from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from topic_miner.config import load_yaml


USER_AGENT = "ai-topic-miner/0.1 public-source-metadata-audit"
WHO_GHE_KEY = ["country_code", "year"]


class PublicSourceRegistryError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


class MetadataClient:
    def __init__(self, timeout: int = 20) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        retry = Retry(
            total=1,
            connect=1,
            read=1,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def get(self, url: str, params: dict[str, Any] | None = None, timeout: int | None = None) -> requests.Response:
        response = self.session.get(url, params=params, timeout=timeout or self.timeout)
        response.raise_for_status()
        return response


def load_ghe_universe(config: dict[str, Any]) -> pd.DataFrame:
    spec = config["universe"]
    path = Path(spec["path"])
    if not path.exists():
        raise PublicSourceRegistryError(f"WHO GHE universe file is missing: {path}")
    frame = pd.read_csv(path)
    missing = {"country_code", "year"} - set(frame.columns)
    if missing:
        raise PublicSourceRegistryError(f"WHO GHE universe is missing columns: {sorted(missing)}")
    universe = frame[WHO_GHE_KEY].drop_duplicates().copy()
    universe["country_code"] = universe["country_code"].astype(str).str.upper()
    universe["year"] = pd.to_numeric(universe["year"], errors="coerce")
    universe = universe.dropna(subset=["country_code", "year"])
    universe["year"] = universe["year"].astype(int)
    universe = universe[
        universe["year"].between(int(spec["start_year"]), int(spec["end_year"]))
    ].sort_values(WHO_GHE_KEY).reset_index(drop=True)
    if universe.duplicated(WHO_GHE_KEY).any():
        raise PublicSourceRegistryError("WHO GHE universe contains duplicate country-year keys")
    country_count = int(universe["country_code"].nunique())
    if country_count != int(spec["expected_countries"]):
        raise PublicSourceRegistryError(
            f"WHO GHE universe has {country_count} countries; expected {spec['expected_countries']}"
        )
    if len(universe) != int(spec["expected_country_years"]):
        raise PublicSourceRegistryError(
            f"WHO GHE universe has {len(universe)} country-years; expected {spec['expected_country_years']}"
        )
    return universe


def registry_frame(config: dict[str, Any]) -> pd.DataFrame:
    frame = pd.DataFrame(config["sources"])
    required = {
        "source_id",
        "name",
        "owner",
        "family",
        "scientific_role",
        "metadata_url",
        "coverage_strategy",
        "access_class",
        "license_status",
        "causal_status",
    }
    missing = required - set(frame.columns)
    if missing:
        raise PublicSourceRegistryError(f"Candidate-source registry is missing fields: {sorted(missing)}")
    if frame["source_id"].duplicated().any():
        duplicates = frame.loc[frame["source_id"].duplicated(), "source_id"].tolist()
        raise PublicSourceRegistryError(f"Duplicate source IDs: {duplicates}")
    return frame.sort_values(["priority_tier", "source_id"]).reset_index(drop=True)


def _probe_source(client: MetadataClient, source: dict[str, Any]) -> dict[str, Any]:
    accessed = _utc_now()
    try:
        # A probe is a liveness snapshot, not an acquisition retry loop. Keeping
        # it single-attempt prevents one protected portal from stalling the audit.
        response = requests.get(
            str(source["metadata_url"]),
            headers={"User-Agent": USER_AGENT},
            timeout=8,
        )
        response.raise_for_status()
        return {
            "source_id": source["source_id"],
            "status": "success",
            "accessed_at_utc": accessed,
            "http_status": response.status_code,
            "content_type": response.headers.get("content-type", ""),
            "content_length": len(response.content),
            "metadata_sha256": _sha256_bytes(response.content),
            "final_url": response.url,
            "detail": "",
        }
    except requests.RequestException as exc:
        response = getattr(exc, "response", None)
        return {
            "source_id": source["source_id"],
            "status": "blocked_or_unavailable",
            "accessed_at_utc": accessed,
            "http_status": getattr(response, "status_code", None),
            "content_type": "",
            "content_length": 0,
            "metadata_sha256": "",
            "final_url": str(source["metadata_url"]),
            "detail": str(exc),
        }


def _coverage_rows(
    source_id: str,
    country_codes: list[str] | set[str],
    years: list[int] | range | set[int],
    coverage_evidence: str,
    temporal_type: str,
    coverage_precision: str,
) -> pd.DataFrame:
    rows = [
        {
            "source_id": source_id,
            "country_code": str(country).upper(),
            "year": int(year),
            "coverage_evidence": coverage_evidence,
            "temporal_type": temporal_type,
            "coverage_precision": coverage_precision,
        }
        for country in sorted(set(country_codes))
        for year in sorted(set(int(value) for value in years))
    ]
    return pd.DataFrame(rows)


def fetch_dhs_coverage(client: MetadataClient, raw_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    country_url = "https://api.dhsprogram.com/rest/dhs/countries"
    survey_url = "https://api.dhsprogram.com/rest/dhs/surveys"
    countries_cache = raw_dir / "dhs_countries.json"
    surveys_cache = raw_dir / "dhs_surveys.json"
    if countries_cache.exists() and surveys_cache.exists():
        countries_payload = json.loads(countries_cache.read_text(encoding="utf-8"))
        surveys_payload = json.loads(surveys_cache.read_text(encoding="utf-8"))
        country_bytes = countries_cache.read_bytes()
        survey_bytes = surveys_cache.read_bytes()
    else:
        countries_response = client.get(country_url, params={"f": "json", "perpage": 500})
        surveys_response = client.get(survey_url, params={"f": "json", "perpage": 5000})
        countries_payload = countries_response.json()
        surveys_payload = surveys_response.json()
        _write_json(countries_cache, countries_payload)
        _write_json(surveys_cache, surveys_payload)
        country_bytes = countries_response.content
        survey_bytes = surveys_response.content
    countries = pd.DataFrame(countries_payload.get("Data") or [])
    surveys = pd.DataFrame(surveys_payload.get("Data") or [])
    if countries.empty or surveys.empty:
        raise PublicSourceRegistryError("DHS metadata API returned no countries or surveys")
    country_map = countries.set_index("DHS_CountryCode")["ISO3_CountryCode"].to_dict()
    surveys["country_code"] = surveys["DHS_CountryCode"].map(country_map)
    surveys["year"] = pd.to_numeric(surveys["SurveyYear"], errors="coerce")
    surveys = surveys.dropna(subset=["country_code", "year"])
    surveys["year"] = surveys["year"].astype(int)
    coverage = surveys[["country_code", "year"]].drop_duplicates()
    coverage["source_id"] = "dhs_surveys"
    coverage["coverage_evidence"] = "observed_official_survey_metadata"
    coverage["temporal_type"] = "survey"
    coverage["coverage_precision"] = "representative_survey_year"
    detail = {
        "country_records": int(len(countries)),
        "survey_records": int(len(surveys)),
        "raw_country_sha256": _sha256_bytes(country_bytes),
        "raw_survey_sha256": _sha256_bytes(survey_bytes),
    }
    return coverage[
        ["source_id", "country_code", "year", "coverage_evidence", "temporal_type", "coverage_precision"]
    ], detail


def fetch_mtf_coverage(client: MetadataClient, raw_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    search_url = "https://microdata.worldbank.org/api/catalog/search"
    search_cache = raw_dir / "worldbank_mtf_search.json"
    if search_cache.exists():
        payload = json.loads(search_cache.read_text(encoding="utf-8"))
    else:
        response = client.get(search_url, params={"sk": "MTF", "ps": 500, "format": "json"})
        payload = response.json()
        _write_json(search_cache, payload)
    search_rows = (payload.get("result") or {}).get("rows") or []
    candidates = [
        row
        for row in search_rows
        if "_MTF_" in str(row.get("idno") or "")
        and ("multi-tier" in str(row.get("title") or "").lower() or "energy access" in str(row.get("title") or "").lower())
    ]
    metadata_rows: list[dict[str, Any]] = []
    coverage_rows: list[dict[str, Any]] = []
    for row in candidates:
        idno = str(row["idno"])
        study_cache = raw_dir / "mtf" / f"{idno}.json"
        if study_cache.exists():
            study_payload = json.loads(study_cache.read_text(encoding="utf-8"))
            study_bytes = study_cache.read_bytes()
        else:
            study_response = client.get(f"https://microdata.worldbank.org/api/catalog/{idno}")
            study_payload = study_response.json()
            _write_json(study_cache, study_payload)
            study_bytes = study_response.content
        dataset = study_payload.get("dataset") or {}
        country_code = idno.split("_", 1)[0].upper()
        year_start = int(dataset.get("year_start") or 0)
        year_end = int(dataset.get("year_end") or year_start)
        access_type = str(dataset.get("data_access_type") or "unknown")
        metadata_rows.append(
            {
                "source_id": "esmap_mtf",
                "idno": idno,
                "catalog_id": dataset.get("id"),
                "country_code": country_code,
                "country_name": dataset.get("nation"),
                "year_start": year_start,
                "year_end": year_end,
                "data_access_type": access_type,
                "title": dataset.get("title"),
                "metadata_sha256": _sha256_bytes(study_bytes),
            }
        )
        if year_start and year_end:
            for year in range(year_start, year_end + 1):
                coverage_rows.append(
                    {
                        "source_id": "esmap_mtf",
                        "country_code": country_code,
                        "year": year,
                        "coverage_evidence": "observed_official_catalog_metadata",
                        "temporal_type": "survey",
                        "coverage_precision": "survey_collection_span",
                    }
                )
    metadata = pd.DataFrame(metadata_rows).sort_values(["country_code", "year_start"])
    _write_csv(raw_dir / "mtf_catalog_inventory.csv", metadata)
    coverage = pd.DataFrame(coverage_rows).drop_duplicates(["source_id", "country_code", "year"])
    detail = {
        "catalog_search_rows": int(len(search_rows)),
        "verified_mtf_studies": int(len(metadata)),
        "public_use_studies": int(metadata["data_access_type"].eq("public").sum()) if not metadata.empty else 0,
        "inventory_path": str(raw_dir / "mtf_catalog_inventory.csv"),
    }
    return coverage, detail


def fetch_worldbank_indicator_coverage(
    client: MetadataClient,
    source: dict[str, Any],
    raw_dir: Path,
    start_year: int,
    end_year: int,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    indicator_id = str(source["indicator_id"])
    url = f"https://api.worldbank.org/v2/country/all/indicator/{indicator_id}"
    cache_path = raw_dir / f"wdi_{indicator_id.replace('.', '_')}.json"
    project_cache_path = Path(
        f"data/raw/infectious_advanced/worldbank/indicator_{indicator_id.replace('.', '_')}.json"
    )
    if cache_path.exists():
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        raw_bytes = cache_path.read_bytes()
    elif project_cache_path.exists():
        rows = json.loads(project_cache_path.read_text(encoding="utf-8"))
        payload = [{"source": "project_audited_cache"}, rows]
        raw_bytes = project_cache_path.read_bytes()
    else:
        response = client.get(
            url,
            params={"format": "json", "date": f"{start_year}:{end_year}", "per_page": 20000},
            timeout=20,
        )
        payload = response.json()
        _write_json(cache_path, payload)
        raw_bytes = response.content
    if not isinstance(payload, list) or len(payload) < 2:
        raise PublicSourceRegistryError(f"WDI returned an unexpected response for {indicator_id}")
    rows = payload[1] or []
    normalized = []
    for row in rows:
        if row.get("value") is None or not row.get("countryiso3code"):
            continue
        try:
            year = int(row.get("date"))
        except (TypeError, ValueError):
            continue
        if year < start_year or year > end_year:
            continue
        normalized.append(
            {
                "source_id": source["source_id"],
                "country_code": str(row["countryiso3code"]).upper(),
                "year": year,
                "coverage_evidence": "observed_non_null_WDI_mirror_value",
                "temporal_type": "annual_or_sparse_country_estimate",
                "coverage_precision": "indicator_value_year",
            }
        )
    coverage = pd.DataFrame(normalized).drop_duplicates(["source_id", "country_code", "year"])
    return coverage, {
        "indicator_id": indicator_id,
        "api_rows": int(len(rows)),
        "non_null_rows": int(len(coverage)),
        "raw_sha256": _sha256_bytes(raw_bytes),
    }


def fetch_glaas_coverage(
    client: MetadataClient,
    source: dict[str, Any],
    raw_dir: Path,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    cache_path = raw_dir / "glaas_2024_25_country_dataset.xlsx"
    if cache_path.exists():
        raw_bytes = cache_path.read_bytes()
    else:
        response = client.get(str(source["data_url"]), timeout=120)
        raw_bytes = response.content
        _write_bytes(cache_path, raw_bytes)
    frame = pd.read_excel(io.BytesIO(raw_bytes), sheet_name="Section A Data", header=4)
    if "ISO_3" not in frame.columns:
        raise PublicSourceRegistryError("GLAAS workbook Section A Data is missing ISO_3")
    countries = sorted(frame["ISO_3"].dropna().astype(str).str.upper().unique())
    coverage = _coverage_rows(
        "glaas_2024_25",
        countries,
        [int(source["coverage_year"])],
        "observed_official_cycle_participation",
        "cycle",
        "cycle_reference_year_outside_main_window",
    )
    return coverage, {
        "participant_country_or_territory_count": len(countries),
        "cycle_year": int(source["coverage_year"]),
        "raw_sha256": _sha256_bytes(raw_bytes),
        "raw_cache_path": str(cache_path),
    }


def build_chirps_potential_coverage(
    source_id: str,
    universe: pd.DataFrame,
    natural_earth_path: Path,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    geometry = gpd.read_file(f"zip://{natural_earth_path}")
    geometry["country_code"] = geometry["ADM0_A3"].replace({"SDS": "SSD"})
    bounds = geometry[["country_code", "geometry"]].copy()
    bounds["min_lat"] = bounds.geometry.bounds["miny"]
    bounds["max_lat"] = bounds.geometry.bounds["maxy"]
    eligible = set(
        bounds.loc[(bounds["max_lat"] >= -60.0) & (bounds["min_lat"] <= 60.0), "country_code"]
    )
    universe_countries = set(universe["country_code"])
    mapped = universe_countries & set(bounds["country_code"])
    eligible = universe_countries & eligible
    years = sorted(universe["year"].unique())
    coverage = _coverage_rows(
        source_id,
        eligible,
        years,
        "inferred_from_official_latitude_extent_and_country_geometry",
        "gridded",
        "potential_land_grid_intersection_not_downloaded",
    )
    return coverage, {
        "geometry_mapped_ghe_countries": len(mapped),
        "eligible_ghe_countries": len(eligible),
        "unmapped_ghe_countries": sorted(universe_countries - mapped),
        "latitude_extent": [-60.0, 60.0],
    }


def build_global_potential_coverage(source_id: str, universe: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    coverage = universe.copy()
    coverage["source_id"] = source_id
    coverage["coverage_evidence"] = "inferred_from_official_global_spatiotemporal_extent"
    coverage["temporal_type"] = "gridded"
    coverage["coverage_precision"] = "potential_grid_coverage_not_downloaded"
    return coverage[
        ["source_id", "country_code", "year", "coverage_evidence", "temporal_type", "coverage_precision"]
    ], {"eligible_ghe_countries": int(universe["country_code"].nunique())}


def summarize_coverage(
    registry: pd.DataFrame,
    coverage: pd.DataFrame,
    universe: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    universe_keys = set(map(tuple, universe[WHO_GHE_KEY].itertuples(index=False, name=None)))
    universe_countries = set(universe["country_code"])
    source_key_sets: dict[str, set[tuple[str, int]]] = {}
    rows = []
    for source in registry.to_dict("records"):
        source_frame = coverage[coverage["source_id"].eq(source["source_id"])].copy()
        keys = set(map(tuple, source_frame[WHO_GHE_KEY].itertuples(index=False, name=None)))
        overlap_keys = keys & universe_keys
        source_key_sets[source["source_id"]] = overlap_keys
        source_countries = set(source_frame["country_code"])
        overlap_countries = source_countries & universe_countries
        temporal_overlap_countries = {str(country_code) for country_code, _ in overlap_keys}
        evidence = sorted(source_frame["coverage_evidence"].dropna().unique())
        rows.append(
            {
                "source_id": source["source_id"],
                "family": source["family"],
                "scientific_role": source["scientific_role"],
                "access_class": source["access_class"],
                "license_status": source["license_status"],
                "coverage_strategy": source["coverage_strategy"],
                "coverage_evidence": " | ".join(evidence) if evidence else "unknown_no_machine_coverage",
                "source_country_count": len(source_countries),
                "source_year_min": int(source_frame["year"].min()) if not source_frame.empty else pd.NA,
                "source_year_max": int(source_frame["year"].max()) if not source_frame.empty else pd.NA,
                "source_country_year_count": len(keys),
                "ghe_country_overlap": len(overlap_countries),
                "ghe_country_overlap_fraction": len(overlap_countries) / len(universe_countries),
                "ghe_countries_with_temporal_overlap": len(temporal_overlap_countries),
                "ghe_temporal_country_overlap_fraction": len(temporal_overlap_countries)
                / len(universe_countries),
                "ghe_country_year_overlap": len(overlap_keys),
                "ghe_country_year_overlap_fraction": len(overlap_keys) / len(universe_keys),
                "coverage_unknown": source_frame.empty,
            }
        )
    summary = pd.DataFrame(rows).sort_values(["ghe_country_year_overlap_fraction", "source_id"], ascending=[False, True])

    source_ids = registry["source_id"].tolist()
    pairwise_rows = []
    for left in source_ids:
        for right in source_ids:
            intersection = source_key_sets[left] & source_key_sets[right]
            union = source_key_sets[left] | source_key_sets[right]
            pairwise_rows.append(
                {
                    "source_id_left": left,
                    "source_id_right": right,
                    "shared_ghe_country_years": len(intersection),
                    "jaccard": len(intersection) / len(union) if union else pd.NA,
                }
            )
    pairwise = pd.DataFrame(pairwise_rows)

    country_matrix = universe[["country_code"]].drop_duplicates().sort_values("country_code").reset_index(drop=True)
    for source_id in source_ids:
        counts = (
            coverage[
                coverage["source_id"].eq(source_id)
                & coverage.set_index(WHO_GHE_KEY).index.isin(pd.MultiIndex.from_tuples(universe_keys))
            ]
            .groupby("country_code")["year"]
            .nunique()
        )
        country_matrix[source_id] = country_matrix["country_code"].map(counts).fillna(0).astype(int)
    return summary.reset_index(drop=True), pairwise, country_matrix


def build_pilot_join(
    coverage: pd.DataFrame,
    ghe_path: Path,
    wdi_path: Path,
    tolerance: int,
) -> pd.DataFrame:
    mtf = coverage[coverage["source_id"].eq("esmap_mtf")][["country_code", "year"]].drop_duplicates()
    dhs = coverage[coverage["source_id"].eq("dhs_surveys")][["country_code", "year"]].drop_duplicates()
    climate = {
        source_id: set(
            map(
                tuple,
                coverage[coverage["source_id"].eq(source_id)][WHO_GHE_KEY].itertuples(index=False, name=None),
            )
        )
        for source_id in ["chirps_v3", "era5_land"]
    }
    ghe = pd.read_csv(ghe_path)
    ghe["year"] = pd.to_numeric(ghe["year"], errors="coerce").astype("Int64")
    mtf = mtf[mtf["year"].between(int(ghe["year"].min()), int(ghe["year"].max()))]
    ghe_presence = set(
        map(
            tuple,
            ghe[ghe["cause_code"].isin([110, 390])][["country_code", "year", "cause_code"]]
            .dropna()
            .itertuples(index=False, name=None),
        )
    )
    wdi = pd.read_csv(wdi_path)
    wanted = wdi[wdi["indicator_id"].isin(["EG.CFT.ACCS.ZS", "EG.ELC.ACCS.ZS"])].copy()
    wdi_presence = set(
        map(
            tuple,
            wanted[["country_code", "year", "indicator_id"]].drop_duplicates().itertuples(index=False, name=None),
        )
    )
    rows = []
    for country_code, year in mtf.sort_values(["country_code", "year"]).itertuples(index=False, name=None):
        candidates = dhs[dhs["country_code"].eq(country_code)]["year"].tolist()
        nearest = min(candidates, key=lambda value: abs(int(value) - int(year))) if candidates else None
        gap = abs(int(nearest) - int(year)) if nearest is not None else None
        row = {
            "country_code": country_code,
            "mtf_year": int(year),
            "nearest_dhs_year": nearest,
            "dhs_year_gap": gap,
            "dhs_within_tolerance": bool(gap is not None and gap <= tolerance),
            "ghe_diarrhoea_available": (country_code, year, 110) in ghe_presence,
            "ghe_lri_available": (country_code, year, 390) in ghe_presence,
            "wdi_clean_cooking_available": (country_code, year, "EG.CFT.ACCS.ZS") in wdi_presence,
            "wdi_electricity_available": (country_code, year, "EG.ELC.ACCS.ZS") in wdi_presence,
            "chirps_potential": (country_code, year) in climate["chirps_v3"],
            "era5_land_potential": (country_code, year) in climate["era5_land"],
        }
        row["metadata_join_ready"] = all(
            [
                row["dhs_within_tolerance"],
                row["ghe_diarrhoea_available"],
                row["ghe_lri_available"],
                row["wdi_clean_cooking_available"],
                row["wdi_electricity_available"],
            ]
        )
        row["microdata_status"] = (
            "BLOCKED_DHS_MICRODATA_AND_GPS_NOT_APPROVED"
            if row["metadata_join_ready"]
            else "NOT_READY_METADATA_OR_TEMPORAL_OVERLAP"
        )
        row["linkage_boundary"] = "Parallel survey/country-year validation only; MTF and DHS household rows cannot be linked."
        rows.append(row)
    return pd.DataFrame(rows)


def decide_routes(
    summary: pd.DataFrame,
    pilot: pd.DataFrame,
    rules: dict[str, Any],
) -> pd.DataFrame:
    by_source = summary.set_index("source_id")
    dhs_countries = int(by_source.loc["dhs_surveys", "ghe_countries_with_temporal_overlap"])
    mtf_countries = int(by_source.loc["esmap_mtf", "ghe_countries_with_temporal_overlap"])
    climate_fraction = min(
        float(by_source.loc["chirps_v3", "ghe_country_overlap_fraction"]),
        float(by_source.loc["era5_land", "ghe_country_overlap_fraction"]),
    )
    join_ready = int(pilot["metadata_join_ready"].sum()) if not pilot.empty else 0
    rows = [
        {
            "route": "DHS/MICS cross-scale microvalidation",
            "decision": "APPLY_DHS_NOW_HOLD_MICS_FOR_FROZEN_OFFICIAL_INVENTORY"
            if dhs_countries >= int(rules["minimum_country_overlap_for_microdata_application"])
            else "HOLD_MICRODATA_APPLICATION_LOW_VERIFIED_COVERAGE",
            "priority": 1,
            "evidence": f"DHS official metadata overlaps {dhs_countries} WHO GHE countries; MICS has no stable verified bulk metadata endpoint.",
            "blocking_condition": "Household/GPS files are not approved and cannot be redistributed.",
            "next_action": "Freeze one child-symptom/care-seeking estimand, restricted-data storage plan, and country list; submit DHS application first.",
        },
        {
            "route": "MTF energy-service-quality calibration",
            "decision": "DOWNLOAD_PUBLIC_MTF_PILOT_AFTER_TERMS_ACCEPTANCE"
            if mtf_countries >= int(rules["minimum_public_mtf_countries_for_pilot"])
            else "HOLD_MTF_TOO_SPARSE",
            "priority": 2,
            "evidence": f"Official World Bank metadata overlaps {mtf_countries} WHO GHE countries; {join_ready} MTF country-years pass the metadata linkage pilot.",
            "blocking_condition": "PUF terms prohibit redistribution; GPS is commonly absent and household rows cannot be joined to DHS rows.",
            "next_action": "Download only the join-ready public-use studies into a restricted local cache and audit fuel stacking/reliability variables.",
        },
        {
            "route": "Climate-shock extension",
            "decision": "DEFER_CLIMATE_MODEL_UNTIL_GEOCODED_CHILD_OUTCOMES"
            if climate_fraction >= float(rules["minimum_country_fraction_for_spatial_potential"])
            else "HOLD_CLIMATE_INSUFFICIENT_SPATIAL_COVERAGE",
            "priority": 3,
            "evidence": f"CHIRPS/ERA5 potential country coverage fraction is {climate_fraction:.3f}, but this is grid availability rather than linked exposure.",
            "blocking_condition": "No approved cluster/district infection outcome and no locked shock estimand; national annual aggregation would remain ecological.",
            "next_action": "After DHS/GPS approval, prespecify one shock, buffer rule, event-time window, negative control and conflict adjustment.",
        },
    ]
    return pd.DataFrame(rows).sort_values("priority")


def source_admission_table(summary: pd.DataFrame, rules: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for row in summary.to_dict("records"):
        source_id = row["source_id"]
        if row["coverage_unknown"]:
            status = "HOLD_METADATA_OR_ACCESS_UNRESOLVED"
        elif source_id in {"chirps_v3", "era5_land"}:
            status = "ADMIT_AS_SPATIAL_EXPOSURE_CANDIDATE_NOT_COUNTRY_COVARIATE"
        elif source_id == "glaas_2024_25":
            status = "ADMIT_CONTEXT_ONLY_NO_2000_2021_TEMPORAL_OVERLAP"
        elif source_id in {"dhs_surveys", "esmap_mtf"}:
            status = "ADMIT_METADATA_APPLY_TERMS_BEFORE_MICRODATA"
        elif source_id in {"wuenic_dpt3", "wuenic_hib3", "jme_stunting", "jme_wasting", "ghed_spending"}:
            status = (
                "ADMIT_PRESPECIFIED_SENSITIVITY_ONLY"
                if float(row["ghe_country_year_overlap_fraction"])
                >= float(rules["minimum_country_year_fraction_for_panel_sensitivity"])
                else "HOLD_OR_USE_SPARSE_SURVEY_SENSITIVITY"
            )
        else:
            status = "HOLD_CONTEXT_ONLY_PENDING_EXPLICIT_ESTIMAND"
        rows.append({**row, "admission_status": status})
    return pd.DataFrame(rows)


def _format_percent(value: float) -> str:
    return f"{100 * value:.1f}%"


def write_five_step_report(
    path: Path,
    registry: pd.DataFrame,
    probes: pd.DataFrame,
    summary: pd.DataFrame,
    pilot: pd.DataFrame,
    decisions: pd.DataFrame,
) -> None:
    by_source = summary.set_index("source_id")
    probe_failures = probes[~probes["status"].eq("success")]
    lines = [
        "# 候选公开数据源五步审计与路线决策",
        "",
        f"生成时间：{_utc_now()}",
        "",
        "## 结论先行",
        "",
        "当前证据支持先申请 DHS、同时开展少量 MTF 能源服务质量校准；气候冲击模型应等到获批的聚类/地区儿童结局可用后再启动。MICS 保留为补充来源，但在冻结官方调查清单前，不把其覆盖写入自动矩阵。",
        "",
        "所有覆盖统计均是数据可得性或潜在可连接性，不是因果识别证据。",
        "",
        "## 第一步：锁定科学缺口与角色",
        "",
        f"注册表包含 {len(registry)} 个候选源，分别标记为微观交叉尺度验证、能源服务质量校准、气候冲击、制度/融资背景和替代解释敏感性。当前 WHO GHE 主论文仍保持描述性筛查边界。",
        "",
        "## 第二步：候选源注册表与自动元数据探测",
        "",
        f"本次自动探测成功 {int(probes['status'].eq('success').sum())}/{len(probes)} 个官方端点；失败或被阻断 {len(probe_failures)} 个。失败端点被保留为显式状态，没有被静默当作零覆盖。",
        "",
        "关键访问边界：DHS/MICS 微观数据需审批；MTF 为 public-use 但禁止未经许可再分发；ERA5-Land 需账户/令牌及许可接受；GLAAS 和 GHED 的数据集级再分发许可仍需按具体文件确认。",
        "",
        "## 第三步：与 WHO GHE 国家—年份宇宙的覆盖重叠",
        "",
        "WHO GHE 基准宇宙为 183 个国家、2000–2021 共 4,026 个国家—年份。主要结果如下：",
        "",
        "| 来源 | GHE国家重叠 | 目标期内重叠国家 | GHE重叠国家—年份 | 覆盖比例 | 覆盖证据 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    display_ids = [
        "dhs_surveys",
        "esmap_mtf",
        "chirps_v3",
        "era5_land",
        "glaas_2024_25",
        "wuenic_dpt3",
        "wuenic_hib3",
        "jme_stunting",
        "jme_wasting",
        "ghed_spending",
    ]
    for source_id in display_ids:
        row = by_source.loc[source_id]
        lines.append(
            f"| `{source_id}` | {int(row['ghe_country_overlap'])} | {int(row['ghe_countries_with_temporal_overlap'])} | {int(row['ghe_country_year_overlap'])} | {_format_percent(float(row['ghe_country_year_overlap_fraction']))} | {row['coverage_evidence']} |"
        )
    lines.extend(
        [
            "",
            "CHIRPS和ERA5的覆盖是依据官方空间/时间范围得到的潜在覆盖，并未伪装成已下载、已聚合的国家暴露；GLAAS 2024/2025 对目标期的国家重叠可用于国家背景，但国家—年份重叠为零，因此不能插值回2000–2021。",
            "",
            "## 第四步：小规模连接试验",
            "",
            f"MTF目录形成 {len(pilot)} 个调查国家—年份单元，其中 {int(pilot['metadata_join_ready'].sum()) if not pilot.empty else 0} 个同时满足：三年内有DHS调查、WHO GHE腹泻/LRI结局存在、WDI清洁烹饪和电力指标存在。",
            "",
            "该试验只验证元数据连接可行性。DHS和MTF来自不同抽样，不能按家庭行记录连接；即使元数据通过，也仍然处于 `BLOCKED_DHS_MICRODATA_AND_GPS_NOT_APPROVED`。",
            "",
            "## 第五步：准入门槛与路线决定",
            "",
            "| 优先级 | 路线 | 决定 | 证据 | 阻断条件 |",
            "|---:|---|---|---|---|",
        ]
    )
    for row in decisions.to_dict("records"):
        lines.append(
            f"| {row['priority']} | {row['route']} | `{row['decision']}` | {row['evidence']} | {row['blocking_condition']} |"
        )
    lines.extend(
        [
            "",
            "## 可复现产物",
            "",
            "- `candidate_source_registry.csv`：静态字段与访问/许可边界。",
            "- `metadata_probe_status.csv`：每个官方端点的真实请求状态、内容类型、大小和哈希。",
            "- `source_country_year_coverage.csv`：观测或明确标记为潜在的覆盖长表。",
            "- `source_coverage_summary.csv`：各来源对 WHO GHE 宇宙的重叠统计。",
            "- `source_pairwise_overlap.csv`：来源两两共享的 WHO GHE 国家—年份。",
            "- `source_country_coverage_matrix.csv`：每个 WHO GHE 国家在各来源中覆盖的年份数。",
            "- `mtf_dhs_metadata_pilot.csv`：MTF—DHS—GHE—WDI 小规模元数据连接试验。",
            "- `source_admission_decisions.csv` 与 `route_decisions.csv`：逐源准入和三条路线决策。",
            "",
            "## 仍需人工完成的外部动作",
            "",
            "DHS/MICS申请、CDS许可接受、MTF PUF条款接受和任何受限原始数据下载均未由本审计代替。公开仓库只应包含代码、元数据、覆盖摘要和许可允许的派生结果。",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_public_source_registry(config_path: str | Path) -> dict[str, Any]:
    config = load_yaml(config_path)
    universe = load_ghe_universe(config)
    registry = registry_frame(config)
    outputs = config["outputs"]
    raw_dir = Path(outputs["raw_dir"])
    processed_dir = Path(outputs["processed_dir"])
    report_dir = Path(outputs["report_dir"])
    for path in [raw_dir, processed_dir, report_dir]:
        path.mkdir(parents=True, exist_ok=True)

    client = MetadataClient(timeout=20)
    probes = []
    coverage_frames: list[pd.DataFrame] = []
    source_details: dict[str, Any] = {}
    start_year = int(config["universe"]["start_year"])
    end_year = int(config["universe"]["end_year"])

    for source in registry.to_dict("records"):
        probe = _probe_source(client, source)
        probes.append(probe)
        strategy = source["coverage_strategy"]
        try:
            if strategy == "dhs_api":
                frame, detail = fetch_dhs_coverage(client, raw_dir)
            elif strategy == "worldbank_mtf_api":
                frame, detail = fetch_mtf_coverage(client, raw_dir)
            elif strategy == "worldbank_indicator":
                indicator_id = str(source["indicator_id"])
                cache_path = raw_dir / f"wdi_{indicator_id.replace('.', '_')}.json"
                project_cache_path = Path(
                    f"data/raw/infectious_advanced/worldbank/indicator_{indicator_id.replace('.', '_')}.json"
                )
                if (
                    probe["status"] != "success"
                    and not cache_path.exists()
                    and not project_cache_path.exists()
                ):
                    frame, detail = pd.DataFrame(), {
                        "coverage_status": "blocked_by_live_probe_and_no_audited_cache",
                        "detail": probe["detail"],
                    }
                else:
                    frame, detail = fetch_worldbank_indicator_coverage(
                        client, source, raw_dir, start_year, end_year
                    )
            elif strategy == "glaas_xlsx":
                frame, detail = fetch_glaas_coverage(client, source, raw_dir)
            elif strategy == "chirps_spatial_potential":
                frame, detail = build_chirps_potential_coverage(
                    source["source_id"], universe, Path(config["universe"]["natural_earth_path"])
                )
            elif strategy == "global_spatial_potential":
                frame, detail = build_global_potential_coverage(source["source_id"], universe)
            else:
                frame, detail = pd.DataFrame(), {"coverage_status": "not_machine_enumerated"}
        except (requests.RequestException, ValueError, KeyError, OSError, PublicSourceRegistryError) as exc:
            frame, detail = pd.DataFrame(), {
                "coverage_status": "blocked_or_unavailable",
                "detail": str(exc),
            }
        if not frame.empty:
            coverage_frames.append(frame)
        source_details[source["source_id"]] = detail

    coverage = (
        pd.concat(coverage_frames, ignore_index=True)
        .drop_duplicates(["source_id", "country_code", "year"])
        .sort_values(["source_id", "country_code", "year"])
        .reset_index(drop=True)
        if coverage_frames
        else pd.DataFrame(
            columns=[
                "source_id",
                "country_code",
                "year",
                "coverage_evidence",
                "temporal_type",
                "coverage_precision",
            ]
        )
    )
    coverage = coverage[
        coverage["country_code"].isin(set(universe["country_code"]))
    ].reset_index(drop=True)
    probes_frame = pd.DataFrame(probes)
    summary, pairwise, country_matrix = summarize_coverage(registry, coverage, universe)
    pilot = build_pilot_join(
        coverage,
        Path(config["universe"]["path"]),
        Path("data/processed/infectious_screen/wdi_services_and_context.csv"),
        int(config["admission_rules"]["maximum_exact_year_tolerance_for_pilot"]),
    )
    decisions = decide_routes(summary, pilot, config["admission_rules"])
    admissions = source_admission_table(summary, config["admission_rules"])

    output_frames = {
        "candidate_source_registry.csv": registry,
        "metadata_probe_status.csv": probes_frame,
        "source_country_year_coverage.csv": coverage,
        "source_coverage_summary.csv": summary,
        "source_pairwise_overlap.csv": pairwise,
        "source_country_coverage_matrix.csv": country_matrix,
        "mtf_dhs_metadata_pilot.csv": pilot,
        "source_admission_decisions.csv": admissions,
        "route_decisions.csv": decisions,
    }
    for name, frame in output_frames.items():
        _write_csv(processed_dir / name, frame)
        _write_csv(report_dir / name, frame)
    _write_json(report_dir / "source_detail_manifest.json", source_details)
    report_path = report_dir / "five_step_decision_report.md"
    write_five_step_report(report_path, registry, probes_frame, summary, pilot, decisions)

    artifacts = {}
    for path in sorted(report_dir.iterdir()):
        if path.is_file() and path.name != "manifest.json":
            artifacts[path.name] = {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
    manifest = {
        "status": "PASS_WITH_RESTRICTED_DATA_GATES",
        "generated_at_utc": _utc_now(),
        "claim_boundary": config["study"]["claim_boundary"],
        "who_ghe_universe": {
            "countries": int(universe["country_code"].nunique()),
            "country_years": int(len(universe)),
            "year_min": int(universe["year"].min()),
            "year_max": int(universe["year"].max()),
        },
        "source_count": int(len(registry)),
        "metadata_probe_success_count": int(probes_frame["status"].eq("success").sum()),
        "metadata_probe_failure_count": int((~probes_frame["status"].eq("success")).sum()),
        "coverage_row_count": int(len(coverage)),
        "route_decisions": decisions.to_dict("records"),
        "artifacts": artifacts,
    }
    _write_json(report_dir / "manifest.json", manifest)
    return manifest


def verify_public_source_registry(config_path: str | Path) -> dict[str, Any]:
    config = load_yaml(config_path)
    universe = load_ghe_universe(config)
    registry = registry_frame(config)
    report_dir = Path(config["outputs"]["report_dir"])
    required = [
        "candidate_source_registry.csv",
        "metadata_probe_status.csv",
        "source_country_year_coverage.csv",
        "source_coverage_summary.csv",
        "source_pairwise_overlap.csv",
        "source_country_coverage_matrix.csv",
        "mtf_dhs_metadata_pilot.csv",
        "source_admission_decisions.csv",
        "route_decisions.csv",
        "five_step_decision_report.md",
        "manifest.json",
    ]
    missing = [name for name in required if not (report_dir / name).exists()]
    if missing:
        raise PublicSourceRegistryError(f"Missing public-source audit artifacts: {missing}")
    summary = pd.read_csv(report_dir / "source_coverage_summary.csv")
    coverage = pd.read_csv(report_dir / "source_country_year_coverage.csv")
    decisions = pd.read_csv(report_dir / "route_decisions.csv")
    country_matrix = pd.read_csv(report_dir / "source_country_coverage_matrix.csv")
    if set(summary["source_id"]) != set(registry["source_id"]):
        raise PublicSourceRegistryError("Coverage summary does not contain the full source registry")
    if len(country_matrix) != universe["country_code"].nunique():
        raise PublicSourceRegistryError("Country coverage matrix is not aligned to all WHO GHE countries")
    if coverage.duplicated(["source_id", "country_code", "year"]).any():
        raise PublicSourceRegistryError("Coverage long table contains duplicate source-country-year keys")
    expected_decisions = {
        "DHS/MICS cross-scale microvalidation",
        "MTF energy-service-quality calibration",
        "Climate-shock extension",
    }
    if set(decisions["route"]) != expected_decisions:
        raise PublicSourceRegistryError("Route decision table is incomplete")
    if not decisions["decision"].str.contains("APPLY_DHS_NOW").any():
        raise PublicSourceRegistryError("DHS decision is not evidence-backed APPLY_DHS_NOW")
    if not decisions["decision"].str.contains("DOWNLOAD_PUBLIC_MTF_PILOT").any():
        raise PublicSourceRegistryError("MTF pilot decision is missing")
    if not decisions["decision"].str.contains("DEFER_CLIMATE").any():
        raise PublicSourceRegistryError("Climate deferral gate is missing")
    return {
        "status": "PASS",
        "source_count": int(len(registry)),
        "universe_country_years": int(len(universe)),
        "coverage_rows": int(len(coverage)),
        "route_decision_count": int(len(decisions)),
    }
