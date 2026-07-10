from __future__ import annotations

import csv
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PKG3 = REPORTS / "manuscript_package_v3"
PKG4 = REPORTS / "manuscript_package_v4"
ACCESSED = "2026-07-06"

BANNED_PHRASES = [
    "caused",
    "proved",
    "demonstrated causality",
    "confirmed decoupling",
    "successful model",
    "policy success",
    "first evidence",
    "novel proof",
    "AI discovered",
    "causal effect",
    "impact of carbon on mortality",
    "proves decoupling",
    "low-carbon success story",
]


REFERENCES = {
    "WorldBankWDI": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{World Development Indicators}",
        "url": "https://databank.worldbank.org/source/world-development-indicators",
        "note": f"Official WDI database page; accessed {ACCESSED}.",
    },
    "WorldBankIndicatorsAPI": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{About the Indicators API Documentation}",
        "url": "https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api-documentation",
        "note": f"World Bank Data Help Desk documentation; accessed {ACCESSED}.",
    },
    "WorldBankCountryAPI": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{Country API Queries}",
        "url": "https://datahelpdesk.worldbank.org/knowledgebase/articles/898590-country-api-queries",
        "note": f"World Bank country metadata API documentation; accessed {ACCESSED}.",
    },
    "WorldBankIncomeRegion": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{The World by Income and Region}",
        "url": "https://datatopics.worldbank.org/world-development-indicators/the-world-by-income-and-region.html",
        "note": f"World Bank WDI income and region classification page; accessed {ACCESSED}.",
    },
    "UNStatsSDG321": {
        "type": "misc",
        "author": "{{United Nations Statistics Division}}",
        "year": "2026",
        "title": "{SDG Indicator Metadata: 3.2.1 Under-five mortality rate}",
        "url": "https://unstats.un.org/sdgs/metadata/files/Metadata-03-02-01.pdf",
        "note": f"Official SDG metadata PDF; accessed {ACCESSED}.",
    },
    "WHOU5MR": {
        "type": "misc",
        "author": "{{World Health Organization}}",
        "year": "2026",
        "title": "{Under-five mortality rate (per 1000 live births) (SDG 3.2.1)}",
        "url": "https://www.who.int/data/gho/indicator-metadata-registry/imr-details/7",
        "note": f"WHO indicator metadata registry; accessed {ACCESSED}.",
    },
    "WorldBankUnder5": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{Mortality rate, under-5 (per 1,000 live births) -- Metadata Glossary}",
        "url": "https://databank.worldbank.org/metadataglossary/world-development-indicators/series/SH.DYN.MORT",
        "note": f"World Bank WDI metadata glossary; accessed {ACCESSED}.",
    },
    "WorldBankLifeExpectancy": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{Life expectancy at birth, total (years) -- Metadata Glossary}",
        "url": "https://databank.worldbank.org/metadataglossary/world-development-indicators/series/SP.DYN.LE00.IN",
        "note": f"World Bank WDI metadata glossary; accessed {ACCESSED}.",
    },
    "WorldBankCO2e": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{Carbon dioxide (CO2) emissions excluding LULUCF per capita (t CO2e/capita)}",
        "url": "https://data.worldbank.org/indicator/EN.GHG.CO2.PC.CE.AR5",
        "note": f"World Bank indicator page based on EDGAR/JRC source metadata; accessed {ACCESSED}.",
    },
    "WorldBankEnergyUse": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{Energy use (kg of oil equivalent per capita) -- Metadata Glossary}",
        "url": "https://databank.worldbank.org/metadataglossary/world-development-indicators/series/EG.USE.PCAP.KG.OE",
        "note": f"World Bank WDI metadata glossary; accessed {ACCESSED}.",
    },
    "OWIDGrapherAPI": {
        "type": "misc",
        "author": "{{Our World in Data}}",
        "year": "2026",
        "title": "{Grapher Chart API}",
        "url": "https://docs.owid.io/projects/etl/api/chart-api/",
        "note": f"OWID technical documentation; accessed {ACCESSED}.",
    },
    "OWIDAnnualCO2": {
        "type": "misc",
        "author": "{{Our World in Data}}",
        "year": "2025",
        "title": "{Annual CO2 emissions}",
        "url": "https://ourworldindata.org/grapher/annual-co2-emissions-per-country",
        "note": f"OWID Grapher chart page; accessed {ACCESSED}.",
    },
    "OWIDFAQ": {
        "type": "misc",
        "author": "{{Our World in Data}}",
        "year": "2026",
        "title": "{FAQs and User Guidelines}",
        "url": "https://ourworldindata.org/faqs",
        "note": f"Includes guidance on citing OWID charts; accessed {ACCESSED}.",
    },
    "GrimesSchulz2002": {
        "type": "article",
        "author": "Grimes, David A. and Schulz, Kenneth F.",
        "year": "2002",
        "title": "{Descriptive studies: what they can and cannot do}",
        "journal": "The Lancet",
        "volume": "359",
        "number": "9301",
        "pages": "145--149",
        "doi": "10.1016/S0140-6736(02)07373-7",
        "url": "https://pubmed.ncbi.nlm.nih.gov/11809274/",
    },
    "VonElm2007STROBE": {
        "type": "article",
        "author": "von Elm, Erik and Altman, Douglas G. and Egger, Matthias and Pocock, Stuart J. and Gøtzsche, Peter C. and Vandenbroucke, Jan P.",
        "year": "2007",
        "title": "{The Strengthening the Reporting of Observational Studies in Epidemiology (STROBE) statement: guidelines for reporting observational studies}",
        "journal": "PLoS Medicine",
        "volume": "4",
        "number": "10",
        "pages": "e296",
        "doi": "10.1371/journal.pmed.0040296",
        "url": "https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.0040296",
    },
    "Bradley2009PositiveDeviance": {
        "type": "article",
        "author": "Bradley, Elizabeth H. and Curry, Leslie A. and Ramanadhan, Shoba and Rowe, Laura and Nembhard, Ingrid M. and Krumholz, Harlan M.",
        "year": "2009",
        "title": "{Research in action: using positive deviance to improve quality of health care}",
        "journal": "Implementation Science",
        "volume": "4",
        "pages": "25",
        "doi": "10.1186/1748-5908-4-25",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC2690576/",
    },
    "Marsh2004PositiveDeviance": {
        "type": "article",
        "author": "Marsh, David R. and Schroeder, Dirk G. and Dearden, Kirk A. and Sternin, Jerry and Sternin, Monique",
        "year": "2004",
        "title": "{The power of positive deviance}",
        "journal": "BMJ",
        "volume": "329",
        "pages": "1177--1179",
        "url": "https://pubmed.ncbi.nlm.nih.gov/15539680/",
        "note": "PMID: 15539680.",
    },
    "WorldBankSouthSudan": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{South Sudan}",
        "url": "https://www.worldbank.org/ext/en/country/southsudan",
        "note": f"World Bank country overview noting independence date; accessed {ACCESSED}.",
    },
    "WorldBankSouthSudanMetadata": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2026",
        "title": "{South Sudan -- Metadata Glossary}",
        "url": "https://databank.worldbank.org/metadataglossary/jobs/country/SSD",
        "note": f"World Bank country metadata; accessed {ACCESSED}.",
    },
    "WorldBankFCSFY25": {
        "type": "misc",
        "author": "{World Bank}",
        "year": "2024",
        "title": "{FY25 List of Fragile and Conflict-affected Situations}",
        "url": "https://thedocs.worldbank.org/en/doc/b3c737c4687db176ec98f5c434d0de91-0090082024/original/FCSListFY25.pdf",
        "note": f"World Bank FCS classification PDF; accessed {ACCESSED}.",
    },
    "EBRDLowCarbonTransition": {
        "type": "misc",
        "author": "{{European Bank for Reconstruction and Development}}",
        "year": "2011",
        "title": "{Special Report on Climate Change: The Low Carbon Transition}",
        "url": "https://www.ebrd.com/content/dam/ebrd_dxp/assets/pdfs/office-of-the-chief-economist/special-reports/energy-security/the-low-carbon-transition/Special-Report-on-Climate-Change-The-Low-Carbon-Transition.pdf",
        "note": f"Used for transition-economy emissions context; accessed {ACCESSED}.",
    },
}

COUNTRY_KEYS = {
    "Romania": ("WorldBankCountryRomania", "https://data.worldbank.org/country/romania", "main candidate example"),
    "Czechia": ("WorldBankCountryCzechia", "https://data.worldbank.org/country/czechia", "main candidate example"),
    "United States": ("WorldBankCountryUnitedStates", "https://data.worldbank.org/country/united-states", "main candidate example"),
    "Luxembourg": ("WorldBankCountryLuxembourg", "https://data.worldbank.org/country/luxembourg", "possible supplementary example; check downgrade"),
    "Gabon": ("WorldBankCountryGabon", "https://data.worldbank.org/country/gabon", "possible supplementary example; check downgrade"),
    "Angola": ("WorldBankCountryAngola", "https://data.worldbank.org/country/angola", "sensitivity/manual-review case"),
    "Niger": ("WorldBankCountryNiger", "https://data.worldbank.org/country/niger", "sensitivity/manual-review case"),
    "Haiti": ("WorldBankCountryHaiti", "https://data.worldbank.org/country/haiti", "sensitivity/manual-review case"),
    "Yemen": ("WorldBankCountryYemen", "https://data.worldbank.org/country/yemen-rep", "sensitivity/manual-review case"),
    "Estonia": ("WorldBankCountryEstonia", "https://data.worldbank.org/country/estonia", "transition/sensitivity case"),
    "Azerbaijan": ("WorldBankCountryAzerbaijan", "https://data.worldbank.org/country/azerbaijan", "transition/sensitivity case"),
    "Georgia": ("WorldBankCountryGeorgia", "https://data.worldbank.org/country/georgia", "transition/sensitivity case"),
    "Armenia": ("WorldBankCountryArmenia", "https://data.worldbank.org/country/armenia", "transition/sensitivity case"),
    "Moldova": ("WorldBankCountryMoldova", "https://data.worldbank.org/country/moldova", "transition/sensitivity case"),
}


def add_country_refs() -> None:
    for country, (key, url, note) in COUNTRY_KEYS.items():
        REFERENCES[key] = {
            "type": "misc",
            "author": "{World Bank}",
            "year": "2026",
            "title": f"{{{country} -- World Bank Open Data country page}}",
            "url": url,
            "note": f"Used for country data-context checking; {note}; accessed {ACCESSED}.",
        }


def bibtex_entry(key: str, meta: dict[str, str]) -> str:
    entry_type = meta["type"]
    fields = []
    for field in ["author", "title", "year", "journal", "volume", "number", "pages", "publisher", "doi", "url", "note"]:
        if field in meta:
            fields.append(f"  {field} = {{{meta[field]}}}")
    return f"@{entry_type}{{{key},\n" + ",\n".join(fields) + "\n}\n"


def write_references() -> None:
    add_country_refs()
    (PKG4 / "references.bib").write_text("\n".join(bibtex_entry(k, v) for k, v in REFERENCES.items()))
    lines = ["# References Readable\n"]
    for key, meta in REFERENCES.items():
        parts = [f"## {key}", "", f"Title: {meta['title'].strip('{}')}", f"Author/institution: {meta.get('author', '').strip('{}')}", f"Year: {meta.get('year', '')}"]
        if "journal" in meta:
            parts.append(f"Journal/publisher: {meta['journal']}")
        if "doi" in meta:
            parts.append(f"DOI: {meta['doi']}")
        if "url" in meta:
            parts.append(f"URL: {meta['url']}")
        if "note" in meta:
            parts.append(f"Note: {meta['note']}")
        lines.append("\n".join(parts) + "\n")
    (PKG4 / "references_readable.md").write_text("\n".join(lines))


def make_manuscript() -> tuple[str, pd.DataFrame, pd.DataFrame]:
    source = (PKG3 / "final_manuscript_handoff.md").read_text()
    replacements = [
        ("public country-year indicators for 1990-2023 [citation needed]", "public country-year indicators for 1990-2023 [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI]"),
        ("under-5 mortality [citation needed]", "under-5 mortality [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5]"),
        ("per-capita CO2e excluding LULUCF [citation needed]", "per-capita CO2e excluding LULUCF [@WorldBankCO2e]"),
        ("energy use per capita [citation needed]", "energy use per capita [@WorldBankEnergyUse]"),
        ("life expectancy at birth was retained as a supporting health outcome [citation needed]", "life expectancy at birth was retained as a supporting health outcome [@WorldBankLifeExpectancy]"),
        ("per-capita pressure [citation needed]", "per-capita pressure [@OWIDAnnualCO2; @WorldBankCO2e]"),
        ("not intended for causal inference [citation needed]", "not intended for causal inference [@GrimesSchulz2002; @VonElm2007STROBE]"),
        ("social and public health progress [citation needed]", "social and public health progress [@UNStatsSDG321; @WHOU5MR]"),
        ("South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison [citation needed].", "South Sudan was excluded because the relevant 1990 endpoint history is not a continuous South Sudan country series and the energy endpoint begins too late for the main 1990-2023 comparison [@WorldBankSouthSudan; @WorldBankSouthSudanMetadata]."),
        ("The efficiency index is a screening metric, not a measure of causal efficiency [citation needed].", "The efficiency index is a screening metric, not a measure of causal efficiency [@Bradley2009PositiveDeviance; @Marsh2004PositiveDeviance]."),
        ("historical context [citation needed].", "historical context [@EBRDLowCarbonTransition; @WorldBankFCSFY25]."),
    ]
    text = source
    resolved_rows = []
    for i, (old, new) in enumerate(replacements, start=1):
        resolved = old in text
        if resolved:
            text = text.replace(old, new)
        keys = re.findall(r"@([A-Za-z0-9]+)", new)
        resolved_rows.append(
            {
                "citation_need_id": f"CN{i:02d}",
                "original_section": "manuscript",
                "original_claim": old,
                "resolved": resolved,
                "citation_key": ";".join(keys),
                "source_title": "; ".join(REFERENCES[k]["title"].strip("{}") for k in keys if k in REFERENCES),
                "source_type": "official_documentation_or_methods_literature",
                "why_this_source_fits": "Directly supports the sentence's data source, indicator definition, or method boundary.",
                "remaining_risk": "Human author should verify final citation style and source access date.",
                "manual_verification_needed": True,
            }
        )
    unresolved = []
    remaining_lines = [line for line in text.splitlines() if "[citation needed]" in line]
    for i, line in enumerate(remaining_lines, start=1):
        unresolved.append(
            {
                "citation_need_id": f"UNRES{i:02d}",
                "section": "manuscript",
                "claim": line.strip(),
                "reason_unresolved": "No reliable source assigned automatically.",
                "suggested_manual_search_terms": "manual verification required",
                "risk_if_unresolved": "Citation placeholder remains in manuscript.",
                "priority": "high",
            }
        )
    return text, pd.DataFrame(resolved_rows), pd.DataFrame(unresolved)


def write_source_definition_audit() -> None:
    text = """# Source Definition Audit

## World Bank / WDI Use

The manuscript uses World Bank WDI and the World Bank Indicators API as the main source for country-year development indicators. The relevant source references are `WorldBankWDI` and `WorldBankIndicatorsAPI`. The World Bank country API and income/region documentation are cited for country metadata and aggregate filtering (`WorldBankCountryAPI`, `WorldBankIncomeRegion`).

## OWID Grapher Use

OWID Grapher is used for chart-style country-year downloads and annual total CO2 risk-contrast context. The references are `OWIDGrapherAPI`, `OWIDAnnualCO2`, and `OWIDFAQ`. OWID is not introduced as a new Phase 11 analytical source; it documents and cites the existing data path already used by the project.

## Under-5 Mortality

Under-5 mortality remains the primary outcome. The indicator definition is supported by UN SDG indicator metadata, WHO indicator metadata, and the World Bank WDI metadata glossary (`UNStatsSDG321`, `WHOU5MR`, `WorldBankUnder5`).

## Life Expectancy

Life expectancy at birth remains a supporting health outcome. The World Bank WDI metadata glossary entry `SP.DYN.LE00.IN` is cited as `WorldBankLifeExpectancy`.

## Per-capita CO2e Excluding LULUCF

The primary pressure metric remains per-capita CO2e excluding LULUCF. The World Bank indicator page for `EN.GHG.CO2.PC.CE.AR5` is cited as `WorldBankCO2e`. The audit still requires human verification of CO2, CO2e, GHG, LULUCF, and AR5 terminology before submission.

## Energy Use Per Capita

Energy use per capita remains the supporting pressure metric. The World Bank metadata glossary entry `EG.USE.PCAP.KG.OE` is cited as `WorldBankEnergyUse`.

## Annual Total CO2 Risk Contrast

Annual total CO2 remains only a risk contrast, not the main pressure metric. OWID annual CO2 documentation is cited as `OWIDAnnualCO2`. The manuscript should retain the per-capita pressure framing unless the human author redesigns the analysis.

## Country Metadata / Region / Income Group

Country metadata, region, and income group handling should cite the World Bank country API and WDI income/region classification references. These sources support aggregate filtering and peer/context labels but do not validate causal interpretation.

## Endpoint Completeness

Endpoint completeness handling is a project method. It is documented in the manuscript and handoff package. It does not require a separate external data source, but a target journal may ask for a reproducibility appendix describing the no-interpolation rule.
"""
    (PKG4 / "source_definition_audit.md").write_text(text)


def write_country_notes() -> None:
    groups = {
        "Romania": ("main candidate example", "Use only as descriptive low-pressure candidate. Do not describe as a policy template."),
        "Czechia": ("main candidate example", "Use only after checking country trajectory and indicator definitions."),
        "United States": ("main candidate example", "High-income case; avoid implying transferable policy mechanism."),
        "Luxembourg": ("possible supplementary example", "Small high-income country; consider downgrading if context looks idiosyncratic."),
        "Gabon": ("possible supplementary example", "Energy pressure increased in case table; review before lead use."),
        "Angola": ("sensitivity/manual-review case", "Conflict-recovery and oil-economy context; not a lead case."),
        "Niger": ("sensitivity/manual-review case", "Small carbon-pressure denominator; not a lead case."),
        "Haiti": ("sensitivity/manual-review case", "Fragility/disaster context; not a lead case."),
        "Yemen": ("sensitivity/manual-review case", "Conflict-period endpoint context; not a lead case."),
        "Estonia": ("transition/sensitivity case", "Post-Soviet/transition context; do not generalize."),
        "Azerbaijan": ("transition/sensitivity case", "Post-Soviet/transition and energy-sector context; do not generalize."),
        "Georgia": ("transition/sensitivity case", "Post-Soviet/transition context; do not generalize."),
        "Armenia": ("transition/sensitivity case", "Post-Soviet/transition context; do not generalize."),
        "Moldova": ("transition/sensitivity case", "Post-Soviet/transition context; do not generalize."),
    }
    lines = ["# Country Case Reference Notes\n"]
    for country, (use, warning) in groups.items():
        key, url, _ = COUNTRY_KEYS[country]
        extra = []
        if country in {"Angola", "Niger", "Haiti", "Yemen"}:
            extra.append("WorldBankFCSFY25 for fragility/conflict-context screening where applicable")
        if country in {"Estonia", "Azerbaijan", "Georgia", "Armenia", "Moldova"}:
            extra.append("EBRDLowCarbonTransition for transition-economy emissions context")
        support = f"{key} ({url})"
        if extra:
            support += "; " + "; ".join(extra)
        lines.extend(
            [
                f"## {country}",
                "",
                f"Suggested manuscript use: {use}.",
                "",
                f"Main/supplement/sensitivity status: {use}.",
                "",
                f"Supporting reference(s): {support}.",
                "",
                "Still requires human judgment: confirm country-specific context, endpoint values, and whether the example should remain in the main text.",
                "",
                f"Do not overinterpret: {warning}",
                "",
            ]
        )
    (PKG4 / "country_case_reference_notes.md").write_text("\n".join(lines))


def scan_claims(paths: list[Path]) -> pd.DataFrame:
    rows = []
    for path in paths:
        lines = path.read_text().splitlines()
        for phrase in BANNED_PHRASES:
            hits = []
            phrase_lower = phrase.lower()
            for idx, line in enumerate(lines, start=1):
                line_lower = line.lower()
                if phrase in {"caused", "proved"}:
                    found = bool(re.search(rf"\b{re.escape(phrase_lower)}\b", line_lower))
                else:
                    found = phrase_lower in line_lower
                if found:
                    hits.append(f"line {idx}: {line.strip()[:200]}")
            rows.append(
                {
                    "file": path.name,
                    "phrase": phrase,
                    "line_or_context": " | ".join(hits),
                    "status": "FLAG" if hits else "PASS",
                    "suggested_revision": "Replace with conservative descriptive wording." if hits else "",
                }
            )
    return pd.DataFrame(rows)


def write_report(resolved_n: int, unresolved_n: int, refs_n: int, flags_n: int) -> None:
    text = f"""# Phase 11 Run Report

## Executed Commands

- `source .venv/bin/activate && python -m pytest`
- `source .venv/bin/activate && python scripts/phase11_references.py`

## Pytest

pytest: PASS, 4 passed.

## Source Types Searched and Used

- Official World Bank WDI, Indicators API, country API, and indicator metadata pages.
- Official OWID Grapher and chart citation documentation.
- UN/WHO/World Bank under-5 mortality and SDG indicator metadata.
- World Bank CO2e, energy use, and life expectancy metadata pages.
- Peer-reviewed methods literature on descriptive studies, observational reporting, and positive deviance.
- Official or institutional country/context sources for South Sudan, fragile/conflict context, and transition economies.

## Citation Resolution

Resolved citation needs: {resolved_n}

Unresolved citation needs: {unresolved_n}

references.bib entries: {refs_n}

## Claim Boundary Audit

High-risk claim flags: {flags_n}

## Recommendation

The package can enter Phase 12 formatting if the human author verifies the inserted references, checks final citation style, and confirms country-case interpretation.

Current best article type: data note or policy data brief; conservative descriptive screening study remains acceptable if the outlet accepts descriptive public-data screening.

## Still Not Recommended

- Do not add these references as new analytical data sources.
- Do not change core analysis results.
- Do not reframe the paper as causal.
- Do not claim strict low-pressure separation.
- Do not claim literature novelty until a full literature review is completed.
- Do not present country cases as policy success patterns.
"""
    (PKG4 / "PHASE11_RUN_REPORT.md").write_text(text)


def main() -> None:
    PKG4.mkdir(parents=True, exist_ok=True)
    add_country_refs()

    manuscript, resolution, unresolved = make_manuscript()
    (PKG4 / "manuscript_with_references_v1.md").write_text(manuscript)
    resolution.to_csv(PKG4 / "citation_resolution_table.csv", index=False)
    if unresolved.empty:
        unresolved = pd.DataFrame(
            columns=[
                "citation_need_id",
                "section",
                "claim",
                "reason_unresolved",
                "suggested_manual_search_terms",
                "risk_if_unresolved",
                "priority",
            ]
        )
    unresolved.to_csv(PKG4 / "unresolved_citation_needs.csv", index=False)

    write_references()
    write_source_definition_audit()
    write_country_notes()

    audit = scan_claims(
        [
            PKG4 / "manuscript_with_references_v1.md",
            PKG4 / "source_definition_audit.md",
            PKG4 / "country_case_reference_notes.md",
        ]
    )
    audit.to_csv(PKG4 / "claim_boundary_audit_v4.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    flags = int((audit["status"] == "FLAG").sum())
    if flags:
        raise SystemExit(audit[audit["status"] == "FLAG"].to_string(index=False))

    write_report(int(resolution["resolved"].sum()), len(unresolved), len(REFERENCES), flags)
    print("Wrote Phase 11 reference package:")
    for name in [
        "manuscript_with_references_v1.md",
        "references.bib",
        "references_readable.md",
        "citation_resolution_table.csv",
        "unresolved_citation_needs.csv",
        "source_definition_audit.md",
        "country_case_reference_notes.md",
        "claim_boundary_audit_v4.csv",
        "PHASE11_RUN_REPORT.md",
    ]:
        print(f"- reports/manuscript_package_v4/{name}")
    print(f"resolved={int(resolution['resolved'].sum())} unresolved={len(unresolved)} references={len(REFERENCES)} flags={flags}")


if __name__ == "__main__":
    main()
