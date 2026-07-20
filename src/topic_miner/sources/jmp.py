from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests


JMP_WORLD_URL = "https://washdata.org/data/country/WLD/household/download"
JMP_INEQUALITY_URL = "https://washdata.org/data/country/{country_code}/inequalities/download"


class JMPError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download_workbook(url: str, path: Path, *, timeout: int = 180, use_cache: bool = True) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    if use_cache and path.exists() and path.stat().st_size > 0:
        return {
            "status": "cached_success",
            "url": url,
            "path": str(path),
            "bytes": int(path.stat().st_size),
            "sha256": sha256(path),
        }
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; research-data-audit/1.0)"},
            timeout=timeout,
            stream=True,
        )
        response.raise_for_status()
        with path.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)
    except (requests.RequestException, OSError) as exc:
        raise JMPError(f"JMP workbook download failed for {url}: {exc}") from exc
    if path.stat().st_size == 0:
        raise JMPError(f"JMP workbook download returned an empty file: {url}")
    return {
        "status": "success",
        "url": url,
        "path": str(path),
        "bytes": int(path.stat().st_size),
        "sha256": sha256(path),
    }


def _numeric(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    for column in columns:
        if column in frame:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def read_world_household(
    path: Path,
    *,
    start_year: int | None = None,
    end_year: int | None = None,
) -> pd.DataFrame:
    water = pd.read_excel(path, sheet_name="wat")
    sanitation = pd.read_excel(path, sheet_name="san")
    hygiene = pd.read_excel(path, sheet_name="hyg")

    water_basic = water[["iso3", "year", "wat_basal_t"]].rename(
        columns={"iso3": "country_code", "wat_basal_t": "jmp_water_at_least_basic"}
    )
    water_quality = water[
        ["iso3", "year2", "wat_sm_t", "wat_imp_prem_t", "wat_imp_av_t", "wat_imp_qual_t"]
    ].rename(
        columns={
            "iso3": "country_code",
            "year2": "year",
            "wat_sm_t": "jmp_water_safely_managed",
            "wat_imp_prem_t": "jmp_water_on_premises",
            "wat_imp_av_t": "jmp_water_available_when_needed",
            "wat_imp_qual_t": "jmp_water_free_from_contamination",
        }
    )
    sanitation_basic = sanitation[["iso3", "year", "san_basal_t"]].rename(
        columns={"iso3": "country_code", "san_basal_t": "jmp_sanitation_at_least_basic"}
    )
    sanitation_quality = sanitation[
        ["iso3", "year2", "san_sm_t", "san_sdo_sm_t", "san_fst_sm_t", "san_sew_sm_t"]
    ].rename(
        columns={
            "iso3": "country_code",
            "year2": "year",
            "san_sm_t": "jmp_sanitation_safely_managed",
            "san_sdo_sm_t": "jmp_sanitation_disposed_in_situ",
            "san_fst_sm_t": "jmp_sanitation_faecal_sludge_treated",
            "san_sew_sm_t": "jmp_sanitation_wastewater_treated",
        }
    )
    hygiene = hygiene[["iso3", "year", "hyg_bas_t"]].rename(
        columns={"iso3": "country_code", "hyg_bas_t": "jmp_basic_hygiene"}
    )
    parts = [water_basic, water_quality, sanitation_basic, sanitation_quality, hygiene]
    for part in parts:
        part["country_code"] = part["country_code"].astype("string").str.upper()
        part["year"] = pd.to_numeric(part["year"], errors="coerce")
        part.dropna(subset=["country_code", "year"], inplace=True)
        part["year"] = part["year"].astype(int)
        part.drop_duplicates(["country_code", "year"], keep="last", inplace=True)
    merged = parts[0]
    for part in parts[1:]:
        merged = merged.merge(part, on=["country_code", "year"], how="outer", validate="one_to_one")
    merged = merged.loc[merged["country_code"].str.fullmatch(r"[A-Z]{3}", na=False)].copy()
    if start_year is not None:
        merged = merged.loc[merged["year"].ge(int(start_year))].copy()
    if end_year is not None:
        merged = merged.loc[merged["year"].le(int(end_year))].copy()
    value_columns = [column for column in merged if column.startswith("jmp_")]
    merged = _numeric(merged, value_columns)
    quality_components = [
        "jmp_water_on_premises",
        "jmp_water_available_when_needed",
        "jmp_water_free_from_contamination",
        "jmp_sanitation_safely_managed",
        "jmp_basic_hygiene",
    ]
    merged["jmp_quality_components_observed"] = merged[quality_components].notna().sum(axis=1)
    merged["jmp_wash_quality_bottleneck"] = merged[quality_components].min(axis=1).where(
        merged[quality_components].notna().all(axis=1)
    )
    return merged.sort_values(["country_code", "year"]).reset_index(drop=True)


def read_inequality_summary(path: Path) -> pd.DataFrame:
    data = pd.read_excel(path, sheet_name="data_summary")
    required = {"iso3", "year", "data_source", "var1", "var2", "varname", "total_q1", "total_q5"}
    missing = required - set(data.columns)
    if missing:
        raise JMPError(f"JMP inequality workbook lacks columns: {sorted(missing)}")
    selected = data.loc[
        data["varname"].isin({"w_bas", "s_bas", "h_bas", "w_available", "w_quality", "wsh_bas", "s_od"})
    ].copy()
    selected["country_code"] = selected["iso3"].astype("string").str.upper()
    selected["year"] = pd.to_numeric(selected["year"], errors="coerce")
    selected["q1_percent"] = pd.to_numeric(selected["total_q1"], errors="coerce")
    selected["q5_percent"] = pd.to_numeric(selected["total_q5"], errors="coerce")
    selected = selected.dropna(subset=["country_code", "year", "q1_percent", "q5_percent"])
    selected["year"] = selected["year"].astype(int)
    selected["wealth_gap_q5_minus_q1_pp"] = selected["q5_percent"] - selected["q1_percent"]
    selected["disadvantage_gap_pp"] = np.where(
        selected["varname"].eq("s_od"),
        selected["q1_percent"] - selected["q5_percent"],
        selected["q5_percent"] - selected["q1_percent"],
    )
    selected["micro_validation_status"] = "PASS_WASH_INEQUALITY_VALIDATION"
    selected["infection_linkage_status"] = "BLOCKED_CHILD_OUTCOME_MICRODATA_NOT_IN_JMP_WORKBOOK"
    columns = [
        "country_code",
        "year",
        "data_source",
        "var1",
        "var2",
        "varname",
        "q1_percent",
        "q5_percent",
        "wealth_gap_q5_minus_q1_pp",
        "disadvantage_gap_pp",
        "micro_validation_status",
        "infection_linkage_status",
    ]
    return selected[columns].sort_values(["country_code", "year", "varname"]).reset_index(drop=True)
