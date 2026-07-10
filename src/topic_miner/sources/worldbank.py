from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import requests


BASE_URL = "https://api.worldbank.org/v2"


class WorldBankError(RuntimeError):
    pass


class WorldBankClient:
    def __init__(self, timeout: int = 30) -> None:
        self.timeout = timeout
        self.session = requests.Session()

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{BASE_URL}/{path.lstrip('/')}"
        params = {"format": "json", **(params or {})}
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise WorldBankError(f"World Bank request failed: {url}: {exc}") from exc
        if response.status_code != 200:
            raise WorldBankError(f"World Bank request failed {response.status_code}: {response.url}")
        try:
            data = response.json()
        except ValueError as exc:
            raise WorldBankError(f"World Bank returned invalid JSON: {response.url}") from exc
        if isinstance(data, list) and data and isinstance(data[0], dict) and "message" in data[0]:
            raise WorldBankError(f"World Bank API message for {response.url}: {data[0]['message']}")
        return data

    def fetch_countries(self, raw_dir: str | Path, use_cache: bool = True) -> pd.DataFrame:
        raw_dir = Path(raw_dir)
        raw_dir.mkdir(parents=True, exist_ok=True)
        cache_path = raw_dir / "countries.json"
        if use_cache and cache_path.exists():
            data = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            data = self._fetch_paginated("country", per_page=400)
            cache_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        rows = []
        for item in data:
            rows.append(
                {
                    "country_code": item.get("id"),
                    "iso3": item.get("iso2Code"),
                    "country_name": item.get("name"),
                    "region_id": (item.get("region") or {}).get("id"),
                    "region_name": (item.get("region") or {}).get("value"),
                    "income_level": (item.get("incomeLevel") or {}).get("value"),
                }
            )
        return pd.DataFrame(rows)

    def _fetch_paginated(self, path: str, per_page: int = 20000, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        params = dict(params or {})
        params["per_page"] = per_page
        params["page"] = 1
        first = self.get(path, params=params)
        if not isinstance(first, list) or len(first) < 2:
            raise WorldBankError(f"Unexpected World Bank response for {path}")
        meta = first[0] or {}
        rows = first[1] or []
        pages = int(meta.get("pages") or 1)
        for page in range(2, pages + 1):
            params["page"] = page
            result = self.get(path, params=params)
            rows.extend(result[1] or [])
        return rows

    def fetch_indicator(
        self,
        spec: dict[str, Any],
        raw_dir: str | Path,
        countries_only: bool = True,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        raw_dir = Path(raw_dir)
        raw_dir.mkdir(parents=True, exist_ok=True)
        indicator_id = spec["id"]
        cache_path = raw_dir / f"indicator_{indicator_id.replace('.', '_')}.json"
        if use_cache and cache_path.exists():
            rows = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            rows = self._fetch_paginated(f"country/all/indicator/{indicator_id}", per_page=20000)
            cache_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

        valid_codes: set[str] | None = None
        if countries_only:
            countries = self.fetch_countries(raw_dir=raw_dir, use_cache=use_cache)
            # World Bank aggregate regions have region_id == "NA".
            valid_codes = set(countries.loc[countries["region_id"] != "NA", "country_code"].dropna())

        normalized = []
        for row in rows:
            value = row.get("value")
            country_code = row.get("countryiso3code")
            if not country_code:
                continue
            if valid_codes is not None and country_code not in valid_codes:
                continue
            try:
                year = int(row.get("date"))
            except (TypeError, ValueError):
                continue
            normalized.append(
                {
                    "source": "worldbank",
                    "dataset": "WDI/World Bank Indicators API",
                    "indicator_id": indicator_id,
                    "indicator_name": spec.get("name") or indicator_id,
                    "theme": spec.get("theme", "unknown"),
                    "role": spec.get("role", "unknown"),
                    "direction": spec.get("direction", "neutral"),
                    "unit": spec.get("unit", ""),
                    "country_code": country_code,
                    "country_name": (row.get("country") or {}).get("value"),
                    "year": year,
                    "value": value,
                }
            )
        df = pd.DataFrame(normalized)
        if not df.empty:
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            df = df.dropna(subset=["value"])
        return df


def fetch_worldbank(specs: list[dict[str, Any]], raw_dir: str | Path, countries_only: bool = True) -> pd.DataFrame:
    client = WorldBankClient()
    frames = []
    for spec in specs:
        frames.append(client.fetch_indicator(spec, raw_dir=raw_dir, countries_only=countries_only))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)
