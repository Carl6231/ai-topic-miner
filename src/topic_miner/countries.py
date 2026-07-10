from __future__ import annotations

from pathlib import Path

import pandas as pd

from topic_miner.sources.worldbank import WorldBankClient


INCOME_GROUP_CODES = {"HIC", "LIC", "LMC", "LMY", "MIC", "UMC", "INX"}


def classify_country_type(country_code: str, country_name: str, region_id: str, income_level: str) -> tuple[bool, str, str]:
    if region_id and region_id != "NA":
        return True, "real_country", "none"
    if country_code == "WLD":
        return False, "world_total", "world_total"
    if country_code in INCOME_GROUP_CODES:
        return False, "income_group", "income_group"
    if income_level == "Aggregates":
        return False, "regional_aggregate", "regional_or_other_aggregate"
    if "world" in country_name.lower():
        return False, "world_total", "world_total"
    return False, "other_aggregate", "other_or_unclassified"


def build_country_metadata(observations: pd.DataFrame, raw_dir: str | Path = "data/raw/worldbank") -> pd.DataFrame:
    client = WorldBankClient()
    countries = client.fetch_countries(raw_dir=raw_dir, use_cache=True)
    rows = []
    for _, row in countries.iterrows():
        code = str(row.get("country_code") or "")
        name = str(row.get("country_name") or "")
        region_id = str(row.get("region_id") or "")
        income_level = str(row.get("income_level") or "")
        is_real, country_type, aggregate_type = classify_country_type(code, name, region_id, income_level)
        rows.append(
            {
                "country_code": code,
                "country_name_metadata": name,
                "region_id": region_id,
                "region_name": row.get("region_name"),
                "income_level": income_level,
                "is_real_country": is_real,
                "country_type": country_type,
                "aggregate_type": aggregate_type,
                "metadata_source": "worldbank_country_endpoint",
            }
        )

    metadata = pd.DataFrame(rows)
    observed = observations[["country_code", "country_name"]].dropna().drop_duplicates("country_code")
    known = set(metadata["country_code"].dropna())
    unknown = observed[~observed["country_code"].isin(known)]
    if not unknown.empty:
        extra = unknown.rename(columns={"country_name": "country_name_metadata"}).copy()
        extra["region_id"] = ""
        extra["region_name"] = ""
        extra["income_level"] = ""
        extra["is_real_country"] = False
        extra["country_type"] = "other_aggregate"
        extra["aggregate_type"] = "other_or_unclassified"
        extra["metadata_source"] = "observed_not_in_worldbank_country_endpoint"
        metadata = pd.concat([metadata, extra[metadata.columns]], ignore_index=True)
    return metadata.sort_values("country_code").reset_index(drop=True)


def attach_country_metadata(observations: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    if observations.empty or metadata.empty:
        return observations.copy()
    cols = [
        "country_code",
        "is_real_country",
        "country_type",
        "aggregate_type",
        "region_id",
        "region_name",
        "income_level",
    ]
    return observations.merge(metadata[cols].drop_duplicates("country_code"), on="country_code", how="left")


def country_filter_summary(observations: pd.DataFrame, filtered: pd.DataFrame) -> dict[str, int]:
    return {
        "country_codes_before_filter": int(observations["country_code"].nunique()) if "country_code" in observations else 0,
        "country_codes_after_filter": int(filtered["country_code"].nunique()) if "country_code" in filtered else 0,
    }
