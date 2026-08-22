# Public-data deep scan for the child infectious-mortality infrastructure project

Date: 2026-07-21

## Scope and decision rule

This scan asks which public or research-accessible datasets could materially strengthen the existing 2000–2021 WHO GHE + WDI descriptive country screen. A source is worth adding only if it closes a named measurement gap, enables cross-scale validation, identifies an implementation mechanism, or supports a separately specified quasi-experimental estimand. More country-level covariates by themselves do not establish causality and can reduce coverage or create mediator/collider adjustment problems.

## Ranked sources

| Rank | Source | What it adds | Access | Main limitation | Recommended role |
|---|---|---|---|---|---|
| 1 | DHS and UNICEF MICS microdata, including approved cluster geography where available | Child diarrhoea/ARI symptoms, care seeking, household WASH, cooking fuel, wealth, nutrition, immunization | Free research access after registration/approval; geographic files have additional controls | Survey rounds are sparse; symptoms are recalled rather than laboratory-confirmed; these data do not provide comparable cause-specific mortality | Household and subnational cross-scale validation, not replacement of WHO GHE mortality |
| 2 | World Bank/ESMAP Multi-Tier Framework (MTF) surveys | Electricity reliability, availability, affordability and quality; cooking fuel stacking, exposure, convenience and safety | Public-use microdata for available country surveys | Limited countries and survey years; GPS often removed | Selected-country validation of the current binary/coverage-based energy indicators |
| 3 | CHIRPS v3 and ERA5-Land | High-resolution rainfall, temperature, soil moisture and related climate shocks | Open gridded data; ERA5-Land is CC-BY | National annual aggregation would add little; spatial linkage and a prespecified shock definition are required | Separate climate-resilience extension linked to clusters/districts, with event-time and falsification analyses |
| 4 | WHO/UNICEF GLAAS | WASH governance, finance, monitoring, regulation, staffing, equity and climate-system capacity | Downloadable cycle datasets and an R package | Low-frequency national self-report; not a direct household exposure | Mechanism/context layer explaining why service coverage and mortality trajectories may be mismatched |
| 5 | WHO/UNICEF immunization estimates, UNICEF/WHO/World Bank Joint Malnutrition Estimates, WHO GHED | PCV/Hib/rotavirus coverage, child stunting/wasting, and health-financing structure | Downloadable aggregate data | Many values are modelled or survey-derived; incomplete or intermittent coverage; possible mediation | Prespecified alternative-explanation/confounding sensitivities rather than a mandatory balanced panel |
| 6 | UCDP, UNHCR, EM-DAT, IATI and World Bank project records | Conflict, displacement, disasters and project/aid timing | Mixed: direct download, token, registration, or terms-limited access | Reporting heterogeneity; project finance and event dates are not household treatment; redistribution restrictions may apply | Exclusions, shock/context controls, or a separately designed policy/event study |
| 7 | WHO Household Energy Database and household-air-pollution measurement database | Survey/census fuel details and empirical household pollution measurements | Household Energy Database requires a research request/data-sharing agreement; measurement database is downloadable | Measurement database covers studies rather than a comparable country-year panel; historical and heterogeneous | Exposure validation and evidence triangulation only |

## Official source checks

- DHS API and access: https://api.dhsprogram.com/ and https://dhsprogram.com/data/
- UNICEF MICS surveys: https://mics.unicef.org/surveys
- World Bank LSMS energy/MTF methods: https://www.worldbank.org/en/programs/lsms/priority-themes/survey-methods/energy
- Example public-use MTF microdata (Nepal 2017): https://microdata.worldbank.org/catalog/3532/study-description
- CHIRPS v3: https://www.chc.ucsb.edu/data/chirps3
- ERA5-Land: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land?tab=overview
- WHO/UNICEF GLAAS: https://glaas.who.int/
- UCDP downloads and API: https://ucdp.uu.se/downloads/ and https://ucdp.uu.se/apidocs/index.html
- WHO Household Energy Database: https://www.who.int/data/gho/data/themes/air-pollution/who-household-energy-db

## Recommended search and admission workflow

1. Lock one scientific gap and one estimand before downloading anything. Label every candidate as outcome, exposure, confounder, mediator, effect modifier, negative control, validation source, or contextual descriptor.
2. Build a source registry recording owner, stable URL/API, vintage/version, years, countries, spatial and temporal resolution, population, variable definitions, access class, licence/redistribution terms, join keys and planned analytical role.
3. Query metadata and small samples first. Do not bulk-download until variable semantics, coverage and licence are verified.
4. Run a coverage-intersection audit against the current WHO GHE country-year universe. Report country counts, year counts, missingness mechanisms and the exact loss from each proposed variable.
5. Harmonize ISO3 codes, boundary changes, survey dates and recall windows. For geospatial microdata, document cluster displacement, buffer rules and administrative-boundary versions.
6. Pilot the most promising linkage in a small overlap set. Require successful join rates, sensible distributions, survey-weighted estimates, reproducible provenance and a clear increment over the existing WDI measures.
7. Apply a go/no-go gate. Admit a source only if it creates a new analysis or closes a known measurement gap without destroying the target population. Otherwise keep it as context or exclude it.

## Best next build

The highest-return extension is a cross-scale validation module combining approved DHS/MICS household/child data with MTF energy-quality data where country-year overlap exists. This directly tests whether national nominal access hides unreliable electricity, fuel stacking or persistent child symptom burden. A second, separate paper could link DHS/MICS clusters or district outcomes to CHIRPS/ERA5-Land shocks. The current global WHO GHE paper should remain a descriptive screen unless a defensible policy rollout, instrument, discontinuity or randomized implementation supplies an explicit causal estimand.

## Legal and inference boundaries

“Publicly described,” “free after registration,” and “freely redistributable” are different. Raw DHS/MICS geographic data, WHO Household Energy Database extracts, EM-DAT data and WHO GHE rows may have use or redistribution constraints. Keep raw restricted data out of public repositories, store access decisions in the source manifest, and publish code plus nonrestricted derived summaries only where the relevant terms permit it. No added dataset, by itself, converts the ecological screen into clinical or causal evidence.
