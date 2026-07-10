# Heterogeneous carbon and energy pressure associated with child survival gains: a cross-country screening study, 1990-2023

## Abstract

Child survival improved in many countries from 1990 to 2023, but the carbon and energy pressure endpoint patterns accompanying those gains were heterogeneous. We conducted a descriptive screening study using public country-year indicators already processed in the ai-topic-miner workflow [@WorldBankWDI; @WorldBankIndicatorsAPI; @OWIDGrapherAPI]. The analysis used observed 1990 and 2023 endpoints rather than a trajectory model. The primary outcome was under-5 mortality [@UNStatsSDG321; @WHOU5MR; @WorldBankUnder5]. The primary pressure metric was per-capita CO2e excluding LULUCF [@WorldBankCO2e], while energy use per capita was retained as a supporting pressure metric [@WorldBankEnergyUse]. Annual total CO2 was retained only as a risk contrast because it is more sensitive to population scale and national economic size than per-person pressure [@OWIDAnnualCO2; @WorldBankCO2e]. After excluding aggregates, endpoint-incomplete countries, and South Sudan because of endpoint non-comparability, the main analysis retained 138 countries. The screen identified 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Candidate examples are provisional and require country-context review before prominent manuscript use. The study is not intended for causal inference [@GrimesSchulz2002; @VonElm2007STROBE].

## Keywords

child survival; under-5 mortality; carbon pressure; energy use; per-capita CO2e; endpoint screening; descriptive screening study; typology; public data

## Introduction

Country-level child survival gains are routinely monitored through public global-health indicators, while carbon and energy indicators are tracked through public development and climate data systems [@UNStatsSDG321; @WHOU5MR; @WorldBankWDI; @OWIDGrapherAPI]. For a screening study, the central question is not whether carbon or energy pressure explains health gains, but how endpoint patterns differ across countries. This article asks whether countries with under-5 mortality improvement from 1990 to 2023 fall into a single pressure pattern or a more heterogeneous set of pathways.

The study is deliberately conservative. It does not estimate national policy performance, does not test mechanisms, and does not rank countries as models for replication. Instead, it organizes existing public indicators into a transparent endpoint typology, identifies cases suitable for manual review, and separates general endpoint patterns from transition/special historical cases.

## Methods

### Data sources and variables

The workflow used public indicator data already downloaded and processed by ai-topic-miner. The primary outcome was under-5 mortality. The primary pressure variable was per-capita CO2e excluding LULUCF. Energy use per capita was used as a supporting pressure variable, and life expectancy at birth was retained as a supporting health variable. Annual total CO2 was not used as the primary pressure metric and was retained only for risk contrast.

### Study sample

The analysis window was 1990-2023. Aggregate regions and non-country units were excluded at the analysis stage. Countries required complete observed endpoints for the main comparison. South Sudan was excluded because the 1990 endpoint is not a continuous South Sudan country series and the energy endpoint starts too late for the main comparison [@WorldBankSouthSudan; @WorldBankSouthSudanMetadata].

### Endpoint calculations

Endpoint change was calculated as the 2023 value minus the 1990 value. Percent change was calculated as `(2023 value - 1990 value) / abs(1990 value) * 100`. No interpolation was used to fill missing endpoints. This is endpoint screening, not a trajectory model.

### Locked typology

The Phase 13 rulebook locks the manuscript-facing typology by mapping the existing Phase 5 labels in `reports/child_health_pressure_typology.csv`. `absolute_decoupling_like` and `relative_decoupling_like` map to `low_pressure_child_survival_gain`; `pressure_intensive_health_gain` maps to `pressure_intensive_child_survival_gain`; and transition-economy or special historical cases map to `transition_or_special_case`.

A standalone numeric cutoff separating modest positive CO2e change from material positive CO2e increase was not recovered from the available scripts or reports. The article therefore does not report a standalone cutoff. Phase 13 treats the positive-change split as implementation-derived from the frozen Phase 5 output and documents that choice in the rulebook and supplement.

### Case selection

Manual case use was governed by endpoint completeness, Phase 7 manual-audit availability, transition/special flags, small-denominator warnings, resource-economy caveats, and conflict or fragility caveats. Low-pressure examples retained for main-text consideration are Romania, United States, Czechia. Pressure-intensive contrast examples retained for main-text consideration are Nepal, Bangladesh. Zambia is downgraded to supplementary status because it was listed as a pressure-intensive candidate but lacks a Phase 7 manual audit. Transition/special cases such as Estonia, Azerbaijan, Georgia, Armenia, Moldova are sensitivity-only.

### Interpretation boundary

The analysis reports co-observed endpoint patterns. It does not control for economic change, population structure, health-system capacity, conflict, policy change, technology, or other confounding factors. The efficiency index used in earlier outputs is a screening metric and not a measure of causal efficiency.

## Results

### Main typology counts

The final main analysis retained 138 countries with complete endpoint evidence. The screen separated 62 low-pressure child survival gain cases, 61 pressure-intensive cases, and 15 transition/special cases. Median under-5 mortality change was -8.65 deaths per 1,000 live births in the low-pressure group, -58.90 in the pressure-intensive group, and -37.70 in the transition/special group. Median per-capita CO2e change was -1.40 tonnes in the low-pressure group, 0.73 tonnes in the pressure-intensive group, and -3.70 tonnes in the transition/special group.

### Low-pressure child survival gain cases

The low-pressure group includes countries where under-5 mortality improved while per-capita CO2e endpoint pressure declined, stayed flat, or was classified in the existing Phase 5 output as modest positive pressure change. Romania, the United States, and Czechia remain the cleanest audited examples for main-text consideration. Gabon and Luxembourg are downgraded to supplementary use because of resource-context, small-country, or missing manual-audit concerns.

### Pressure-intensive contrast cases

The pressure-intensive group is nearly as large as the low-pressure group. This matters because it prevents a one-directional low-pressure narrative. Nepal and Bangladesh remain audited contrast examples for main-text consideration. Zambia, Ethiopia, and Guatemala remain supplementary candidates because they lack Phase 7 manual audits in the current package.

### Transition/special cases

The transition/special category contains 15 countries and includes post-Soviet or transition-economy cases. Estonia, Azerbaijan, Georgia, Armenia, and Moldova are retained only for sensitivity and background interpretation. These cases should not be presented as transferable pathways.

## Discussion

This descriptive screen supports a conservative conclusion: child survival gains from 1990 to 2023 were associated with heterogeneous carbon and energy endpoint patterns. A low-pressure group exists, but a similarly large pressure-intensive group also exists. Transition/special cases require separate interpretation.

The main contribution is not a mechanistic claim. It is a reproducible endpoint-screening package that separates broad patterns, caveated examples, and sensitivity-only cases. The package is most suitable for a descriptive screening article, data note, or policy data brief.

## Limitations

Several limitations should remain explicit. First, the analysis uses endpoints rather than a trajectory model. Second, it does not adjust for economic, demographic, health-system, conflict, policy, technology, or measurement confounders. Third, the positive-change split between relative low-pressure-like and pressure-intensive labels is locked from the existing Phase 5 output, so it should be cited as an implementation-derived classification rather than a standalone cutoff rule. Fourth, country examples remain candidates for interpretation rather than policy templates. Fifth, South Sudan is excluded because the endpoint series is not comparable for this question.

## Conclusion

The final Phase 13 package supports a conservative manuscript framing: countries with child survival gains from 1990 to 2023 followed heterogeneous carbon and energy pressure endpoint patterns. The work can proceed to target-journal formatting as a conditional descriptive screening package, with final human checks on country context, figure labels, and target-specific citation style.
