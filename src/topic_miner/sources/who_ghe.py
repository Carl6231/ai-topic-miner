from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests


BASE_URL = "https://xmart-api-public.who.int"
GHE_PATH = "/DEX_CMS/GHE_FULL"
UNDER5_AGE_CODES = ("Y0T1", "Y1T4")
GHE_RELEASE = "Global Health Estimates 2021"
GHE_METHOD_VERSION = "Deaths by Cause, Age, Sex, by Country and by Region, 2000-2021; published 2024"
GHE_LICENSE_SNAPSHOT = {
    "status": "BLOCKER_GHE_REDISTRIBUTION_LICENSE",
    "terms_url": "https://www.who.int/about/policies/terms-of-use",
    "detail": "No dataset-specific Creative Commons licence was identified on the GHE download page.",
}


class WhoGheError(RuntimeError):
    pass


class WhoGheClient:
    def __init__(self, timeout: int = 60) -> None:
        self.timeout = timeout
        self.session = requests.Session()

    def get(self, url_or_path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = url_or_path if url_or_path.startswith("http") else f"{BASE_URL}{url_or_path}"
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise WhoGheError(f"WHO GHE request failed: {url}: {exc}") from exc
        if response.status_code != 200:
            raise WhoGheError(f"WHO GHE request failed {response.status_code}: {response.url}")
        try:
            payload = response.json()
        except ValueError as exc:
            raise WhoGheError(f"WHO GHE returned invalid JSON: {response.url}") from exc
        if not isinstance(payload, dict) or "value" not in payload:
            raise WhoGheError(f"WHO GHE returned an unexpected response: {response.url}")
        return payload

    def _fetch_paginated(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        payload = self.get(path, params=params)
        rows = list(payload.get("value") or [])
        next_url = payload.get("@odata.nextLink")
        while next_url:
            payload = self.get(str(next_url))
            rows.extend(payload.get("value") or [])
            next_url = payload.get("@odata.nextLink")
        return rows

    def fetch_cause(
        self,
        cause_code: int,
        raw_dir: str | Path,
        start_year: int = 2000,
        end_year: int = 2021,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        accessed_at_utc = datetime.now(timezone.utc).isoformat()
        raw_dir = Path(raw_dir)
        raw_dir.mkdir(parents=True, exist_ok=True)
        cache_path = raw_dir / f"ghe_under5_v2_cause_{cause_code}_{start_year}_{end_year}.json"
        meta_path = cache_path.with_suffix(".meta.json")
        if use_cache and cache_path.exists():
            try:
                rows = json.loads(cache_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise WhoGheError(f"WHO GHE cache is unreadable: {cache_path}: {exc}") from exc
            acquisition_status = "cached_success"
        else:
            age_filter = " or ".join(
                f"DIM_AGEGROUP_CODE eq '{age_code}'" for age_code in UNDER5_AGE_CODES
            )
            filters = (
                "DIM_SEX_CODE eq 'TOTAL' "
                f"and ({age_filter}) "
                f"and DIM_YEAR_CODE ge {int(start_year)} "
                f"and DIM_YEAR_CODE le {int(end_year)} "
                f"and DIM_GHECAUSE_CODE eq {int(cause_code)}"
            )
            params = {
                "$filter": filters,
                "$select": (
                    "DIM_COUNTRY_CODE,DIM_YEAR_CODE,DIM_AGEGROUP_CODE,DIM_SEX_CODE,"
                    "DIM_GHECAUSE_CODE,DIM_GHECAUSE_TITLE,ATTR_POPULATION_NUMERIC,"
                    "VAL_DTHS_COUNT_NUMERIC,VAL_DTHS_COUNT_LOW,VAL_DTHS_COUNT_HIGH,"
                    "VAL_DTHS_RATE100K_NUMERIC"
                ),
                "$orderby": "DIM_COUNTRY_CODE,DIM_YEAR_CODE,DIM_AGEGROUP_CODE",
                "$top": 10000,
            }
            rows = self._fetch_paginated(
                GHE_PATH,
                params=params,
            )
            cache_path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            meta_path.write_text(
                json.dumps(
                    {
                        "table_url": f"{BASE_URL}{GHE_PATH}",
                        "params": params,
                        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                        "http_status": 200,
                        "record_count": len(rows),
                        "field_dictionary": list(rows[0]) if rows else [],
                        "who_release": GHE_RELEASE,
                        "method_version": GHE_METHOD_VERSION,
                        "license_snapshot": GHE_LICENSE_SNAPSHOT,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            acquisition_status = "success"

        required = {
            "DIM_COUNTRY_CODE",
            "DIM_YEAR_CODE",
            "DIM_AGEGROUP_CODE",
            "DIM_SEX_CODE",
            "DIM_GHECAUSE_CODE",
            "DIM_GHECAUSE_TITLE",
            "ATTR_POPULATION_NUMERIC",
            "VAL_DTHS_COUNT_NUMERIC",
            "VAL_DTHS_RATE100K_NUMERIC",
        }
        frame = pd.DataFrame(rows)
        if frame.empty:
            return frame
        missing = required - set(frame.columns)
        if missing:
            raise WhoGheError(f"WHO GHE response is missing fields: {sorted(missing)}")
        key_cols = [
            "DIM_COUNTRY_CODE",
            "DIM_YEAR_CODE",
            "DIM_AGEGROUP_CODE",
            "DIM_SEX_CODE",
            "DIM_GHECAUSE_CODE",
        ]
        if frame.duplicated(key_cols).any():
            raise WhoGheError(f"WHO GHE response contains duplicate dimension keys for cause {cause_code}")
        for column in ["ATTR_POPULATION_NUMERIC", "VAL_DTHS_COUNT_NUMERIC", "VAL_DTHS_RATE100K_NUMERIC"]:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        if frame["ATTR_POPULATION_NUMERIC"].isna().any() or frame["ATTR_POPULATION_NUMERIC"].le(0).any():
            raise WhoGheError(f"WHO GHE response contains invalid population values for cause {cause_code}")
        if frame["VAL_DTHS_COUNT_NUMERIC"].isna().any() or frame["VAL_DTHS_COUNT_NUMERIC"].lt(0).any():
            raise WhoGheError(f"WHO GHE response contains invalid death counts for cause {cause_code}")
        recomputed_rate = 100000 * frame["VAL_DTHS_COUNT_NUMERIC"] / frame["ATTR_POPULATION_NUMERIC"]
        rate_difference = (recomputed_rate - frame["VAL_DTHS_RATE100K_NUMERIC"]).abs()
        if frame["VAL_DTHS_RATE100K_NUMERIC"].isna().any() or rate_difference.gt(0.011).any():
            raise WhoGheError(f"WHO GHE age-cell death rates do not reconcile for cause {cause_code}")
        frame.attrs.update(
            {
                "raw_record_count": int(len(frame)),
                "raw_sha256": hashlib.sha256(cache_path.read_bytes()).hexdigest(),
                "cache_path": str(cache_path),
                "metadata_path": str(meta_path),
                "acquisition_status": acquisition_status,
                "accessed_at_utc": accessed_at_utc,
                "http_status": None if acquisition_status == "cached_success" else 200,
                "transport_status": "cache_hit" if acquisition_status == "cached_success" else "http_success",
                "field_dictionary": list(frame.columns),
                "who_release": GHE_RELEASE,
                "method_version": GHE_METHOD_VERSION,
                "license_snapshot": GHE_LICENSE_SNAPSHOT,
            }
        )
        return frame


def normalize_under5_outcomes(raw: pd.DataFrame) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame()

    frame = raw.copy()
    numeric_cols = [
        "DIM_YEAR_CODE",
        "DIM_GHECAUSE_CODE",
        "ATTR_POPULATION_NUMERIC",
        "VAL_DTHS_COUNT_NUMERIC",
    ]
    for column in numeric_cols:
        if column in frame:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame[
        frame["DIM_AGEGROUP_CODE"].isin(UNDER5_AGE_CODES)
        & frame["DIM_SEX_CODE"].eq("TOTAL")
    ].dropna(
        subset=[
            "DIM_COUNTRY_CODE",
            "DIM_YEAR_CODE",
            "DIM_GHECAUSE_CODE",
            "ATTR_POPULATION_NUMERIC",
            "VAL_DTHS_COUNT_NUMERIC",
        ]
    )

    group_cols = [
        "DIM_COUNTRY_CODE",
        "DIM_YEAR_CODE",
        "DIM_GHECAUSE_CODE",
        "DIM_GHECAUSE_TITLE",
    ]
    grouped = frame.groupby(group_cols, dropna=False)
    outcome = grouped.agg(
        under5_population=("ATTR_POPULATION_NUMERIC", "sum"),
        under5_deaths=("VAL_DTHS_COUNT_NUMERIC", "sum"),
        age_group_count=("DIM_AGEGROUP_CODE", "nunique"),
    ).reset_index()
    outcome = outcome.rename(
        columns={
            "DIM_COUNTRY_CODE": "country_code",
            "DIM_YEAR_CODE": "year",
            "DIM_GHECAUSE_CODE": "cause_code",
            "DIM_GHECAUSE_TITLE": "cause_name",
        }
    )
    outcome["year"] = outcome["year"].astype(int)
    outcome["cause_code"] = outcome["cause_code"].astype(int)
    outcome["complete_under5_age_coverage"] = outcome["age_group_count"].eq(len(UNDER5_AGE_CODES))
    valid_population = outcome["under5_population"].gt(0)
    outcome["under5_death_rate_per_100k"] = pd.NA
    outcome.loc[valid_population, "under5_death_rate_per_100k"] = (
        100000
        * outcome.loc[valid_population, "under5_deaths"]
        / outcome.loc[valid_population, "under5_population"]
    )
    return outcome.sort_values(["cause_code", "country_code", "year"]).reset_index(drop=True)


def fetch_under5_outcomes(
    cause_specs: list[dict[str, Any]],
    raw_dir: str | Path,
    start_year: int = 2000,
    end_year: int = 2021,
    expected_country_count: int = 183,
    statuses: list[dict[str, Any]] | None = None,
) -> pd.DataFrame:
    client = WhoGheClient()
    frames: list[pd.DataFrame] = []
    statuses = statuses if statuses is not None else []
    for spec in cause_specs:
        cause_code = int(spec["code"])
        required = bool(spec.get("required", True))
        try:
            raw = client.fetch_cause(
                cause_code,
                raw_dir=raw_dir,
                start_year=start_year,
                end_year=end_year,
            )
            expected_year_count = end_year - start_year + 1
            expected_raw_rows = expected_country_count * expected_year_count * len(UNDER5_AGE_CODES)
            expected_normalized_rows = expected_country_count * expected_year_count
            if (
                len(raw) != expected_raw_rows
                or raw["DIM_COUNTRY_CODE"].nunique() != expected_country_count
                or set(pd.to_numeric(raw["DIM_YEAR_CODE"]).astype(int))
                != set(range(start_year, end_year + 1))
                or set(raw["DIM_AGEGROUP_CODE"]) != set(UNDER5_AGE_CODES)
            ):
                raise WhoGheError(
                    f"WHO GHE annual core is incomplete for cause {cause_code}: "
                    f"expected {expected_raw_rows} rows, {expected_country_count} countries, "
                    f"and years {start_year}-{end_year}; received {len(raw)} rows and "
                    f"{raw['DIM_COUNTRY_CODE'].nunique()} countries"
                )
            normalized = normalize_under5_outcomes(raw)
            if len(normalized) != expected_normalized_rows or not normalized[
                "complete_under5_age_coverage"
            ].all():
                raise WhoGheError(
                    f"WHO GHE under-five construction is incomplete for cause {cause_code}"
                )
        except WhoGheError as exc:
            statuses.append(
                {
                    "source": "who_ghe",
                    "cause_code": cause_code,
                    "required": required,
                    "status": "blocked_by_source_or_network",
                    "accessed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "http_status": None,
                    "transport_status": "request_or_validation_failed",
                    "observation_count": 0,
                    "field_dictionary": [],
                    "who_release": GHE_RELEASE,
                    "method_version": GHE_METHOD_VERSION,
                    "license_snapshot": GHE_LICENSE_SNAPSHOT,
                    "detail": str(exc),
                }
            )
            if required:
                raise
            continue
        status = raw.attrs.get("acquisition_status", "success") if not normalized.empty else "empty"
        statuses.append(
            {
                "source": "who_ghe",
                "cause_code": cause_code,
                "required": required,
                "status": status,
                "accessed_at_utc": raw.attrs.get("accessed_at_utc", ""),
                "http_status": raw.attrs.get("http_status"),
                "transport_status": raw.attrs.get("transport_status", ""),
                "observation_count": int(len(normalized)),
                "raw_record_count": int(raw.attrs.get("raw_record_count", len(raw))),
                "raw_sha256": raw.attrs.get("raw_sha256", ""),
                "raw_cache_path": raw.attrs.get("cache_path", ""),
                "request_metadata_path": raw.attrs.get("metadata_path", ""),
                "field_dictionary": raw.attrs.get("field_dictionary", []),
                "who_release": raw.attrs.get("who_release", GHE_RELEASE),
                "method_version": raw.attrs.get("method_version", GHE_METHOD_VERSION),
                "license_snapshot": raw.attrs.get("license_snapshot", GHE_LICENSE_SNAPSHOT),
                "detail": "" if not normalized.empty else "no observations returned",
            }
        )
        if required and normalized.empty:
            raise WhoGheError(f"WHO GHE returned no observations for required cause {cause_code}")
        if not normalized.empty:
            frames.append(normalized)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
