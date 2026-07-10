# Locked Typology Rulebook

## Scope

This rulebook freezes the current endpoint-screening typology for the Phase 13 manuscript package. It does not redesign the analysis and does not add data sources.

## Analysis window

The analysis window is 1990-2023. Endpoint comparisons use observed country endpoints in that window.

## Main outcome

The main outcome is under-5 mortality. Endpoint change is computed as the value at 2023 minus the value at 1990. A negative change means lower under-5 mortality at the endpoint.

Percent change is computed as `(end_value - start_value) / abs(start_value) * 100`. Countries with missing start or end values, or invalid start denominators for percent change, are not eligible for the main endpoint evidence set.

## Main pressure metric

The main pressure metric is per-capita CO2e excluding LULUCF. Endpoint change and percent change use the same formulas as the main outcome. The pressure metric is interpreted descriptively as a per-person carbon-pressure endpoint pattern.

## Supporting variables

energy use per capita is a supporting pressure variable. life expectancy at birth is a supporting health outcome. They can support interpretation and figure/table checks, but they do not replace the main outcome-pressure pairing.

Annual total CO2 is only a risk contrast. It is not the main pressure metric because it is strongly affected by population scale and national economic size.

## Exclusions before main interpretation

Aggregate regions and non-country units are excluded from the analysis-stage evidence set. South Sudan is excluded from the main analysis because the 1990 endpoint is not a continuous South Sudan country series and the energy endpoint begins too late for the 1990-2023 comparison. Countries with incomplete endpoints for the main variables are excluded from the main evidence set and may appear only in audit or sensitivity materials.

## Transition or special-case rule

Countries in the post-Soviet or transition-economy list are marked as `transition_or_special_case`: ARM, AZE, BLR, EST, GEO, KAZ, KGZ, LTU, LVA, MDA, RUS, TJK, TKM, UKR, UZB. These cases are retained for sensitivity and transparency, but are not interpreted as transferable country pathways.

## Manuscript-facing typology mapping

The locked manuscript typology is generated from the existing Phase 5 typology labels in `reports/child_health_pressure_typology.csv`:

| Existing Phase 5 label | Locked manuscript label | Rule status |
| --- | --- | --- |
| `absolute_decoupling_like` | `low_pressure_child_survival_gain` | under-5 mortality improved and per-capita CO2e endpoint change was <= 0 |
| `relative_decoupling_like` | `low_pressure_child_survival_gain` | inherited from existing Phase 5 label; not strict absolute low-pressure evidence |
| `pressure_intensive_health_gain` | `pressure_intensive_child_survival_gain` | inherited from existing Phase 5 label |
| `transition_or_special_case` | `transition_or_special_case` | country-code flag takes precedence |
| `insufficient_data` | excluded or sensitivity-only | endpoint evidence insufficient for the main evidence set |

## Modest versus material positive CO2e boundary

A standalone single numeric cutoff separating modest positive CO2e change from material positive CO2e increase was not recovered from the available scripts or reports. Existing CSV labels overlap on raw endpoint change: the largest relative low-pressure-like positive CO2e change is 3.462, while the smallest pressure-intensive positive CO2e change is 0.046. Therefore Phase 13 locks the reproducible manuscript typology by mapping the existing Phase 5 labels, not by inventing or implying a hidden cutoff.

This is resolved for the Phase 13 package by methodological disclosure: the manuscript no longer claims a standalone numeric cutoff for the positive-change split. The positive-change split is explicitly implementation-derived from the existing Phase 5 output and must be described that way in any formatted submission.

## Reproducibility rule used in Phase 13

Phase 13 reproduces the published counts by applying the deterministic mapping above to the existing Phase 5 typology file. This reproduces 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases in the 138-country main analysis set. It is reproducible from the frozen CSV. No standalone positive-change cutoff should be reported unless a future audit recovers the original implementation source.
