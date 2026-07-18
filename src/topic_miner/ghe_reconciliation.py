from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
import requests


ANCHOR_URLS = {
    2000: "https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2000.xlsx?sfvrsn=fad0cc1a_5",
    2010: "https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_age_sex_2010_new.xlsx?sfvrsn=7b8f1cd0_6",
    2015: "https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2015.xlsx?sfvrsn=ef03f276_5",
    2019: "https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2019.xlsx?sfvrsn=af73850f_5",
    2020: "https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2020.xlsx?sfvrsn=1658d249_5",
    2021: "https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2021.xlsx?sfvrsn=91763f5c_5",
}


class GheReconciliationError(RuntimeError):
    pass


def reconcile_ghe_anchors(
    outcomes: pd.DataFrame,
    cause_codes: list[int],
    expected_country_count: int,
    report_dir: str | Path,
) -> dict[str, Any]:
    report_dir = Path(report_dir)
    rows = []
    for year, url in ANCHOR_URLS.items():
        try:
            response = requests.get(url, timeout=120)
            response.raise_for_status()
            content = response.content
            workbook = pd.read_excel(
                BytesIO(content), sheet_name="0-4", header=None, engine="openpyxl"
            )
        except (requests.RequestException, ImportError, ValueError) as exc:
            raise GheReconciliationError(
                f"WHO GHE XLSX anchor retrieval or parsing failed for {year}: {exc}"
            ) from exc
        country_codes = workbook.iloc[7, 7:].dropna().astype(str)
        for cause_code in cause_codes:
            cause_rows = workbook[
                workbook.iloc[:, 0].eq("Persons")
                & pd.to_numeric(workbook.iloc[:, 1], errors="coerce").eq(cause_code)
            ]
            if len(cause_rows) != 1:
                raise GheReconciliationError(
                    f"Expected one Persons row for GHE cause {cause_code} in {year}; "
                    f"found {len(cause_rows)}"
                )
            xlsx_values = pd.to_numeric(
                cause_rows.iloc[0, 7 : 7 + len(country_codes)], errors="coerce"
            )
            xlsx = pd.DataFrame(
                {
                    "country_code": country_codes.to_numpy(),
                    "xlsx_under5_deaths": xlsx_values.to_numpy() * 1000,
                }
            )
            odata = outcomes[
                outcomes["year"].eq(year) & outcomes["cause_code"].eq(cause_code)
            ][["country_code", "under5_deaths"]]
            compared = xlsx.merge(odata, on="country_code", how="inner")
            difference = (compared["xlsx_under5_deaths"] - compared["under5_deaths"]).abs()
            rows.append(
                {
                    "year": year,
                    "cause_code": cause_code,
                    "xlsx_country_codes": int(xlsx["country_code"].nunique()),
                    "odata_country_codes": int(odata["country_code"].nunique()),
                    "matched_country_codes": int(compared["country_code"].nunique()),
                    "max_absolute_difference_deaths": float(difference.max()),
                    "median_absolute_difference_deaths": float(difference.median()),
                    "countries_over_0_02_deaths_difference": int(difference.gt(0.02).sum()),
                    "workbook_sha256": hashlib.sha256(content).hexdigest(),
                    "workbook_bytes": len(content),
                    "source_url": url,
                    "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                    "http_status": int(response.status_code),
                    "field_dictionary": "0-4 sheet: sex, cause code, ISO3 country columns, deaths in thousands",
                    "who_release": "Global Health Estimates 2021",
                    "method_version": "Deaths by Cause, Age, Sex, by Country and by Region, 2000-2021; published 2024",
                    "license_status": "BLOCKER_GHE_REDISTRIBUTION_LICENSE",
                    "license_terms_url": "https://www.who.int/about/policies/terms-of-use",
                }
            )

    audit = pd.DataFrame(rows)
    passed = (
        audit["matched_country_codes"].eq(expected_country_count).all()
        and audit["countries_over_0_02_deaths_difference"].eq(0).all()
    )
    payload = {
        "status": "PASS_UNDER5_RECONCILIATION" if passed else "BLOCKED_UNDER5_RECONCILIATION",
        "years": sorted(ANCHOR_URLS),
        "cause_codes": cause_codes,
        "rows": int(len(audit)),
        "maximum_absolute_difference_deaths": float(
            audit["max_absolute_difference_deaths"].max()
        ),
        "note": (
            "XLSX 0-4 Persons values are thousands and were multiplied by 1000 "
            "before comparison; workbook bytes were not persisted."
        ),
    }
    report_dir.mkdir(parents=True, exist_ok=True)
    audit.to_csv(report_dir / "xlsx_anchor_reconciliation.csv", index=False)
    (report_dir / "xlsx_anchor_reconciliation.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if not passed:
        raise GheReconciliationError(payload["status"])
    return payload
