# Climate resilience, energy quality, and cross-scale validation protocol

Status: **three separate blocked extensions**. They are not added to the main
paper merely to increase model count.

## Climate-shock resilience

Primary shock: one prespecified flood or extreme-rainfall definition from an
audited gridded or event source. Primary estimand: the post-shock infectious-
mortality anomaly contrast between high and low pre-shock dual-infrastructure
states. Exposure geography, event time, severity, pre-period, and outcome lag
must be frozen before inspecting mortality responses.

Required checks are event-time leads, alternate shock thresholds, unaffected
causes, spatial spillover buffers, conflict exclusions, surveillance-quality
restrictions, and source-vintage replication. Fewer than five comparable
pre-shock years, unresolved event geography, or selective event inclusion
produces `BLOCKED_CLIMATE_SHOCK_INPUT_NOT_ACQUIRED`. Because no audited shock
panel is currently present, the module remains a separate-paper protocol.

## Household energy service quality

National clean-cooking and electricity access do not demonstrate exclusive
clean-fuel use, absence of fuel stacking, low PM2.5/CO exposure, or reliable
electricity. Validation requires dated, survey-weighted household observations
of actual fuel/stove use, purchases, stove monitors or exposure, and outage
duration. Cross-survey harmonization must preserve rural/urban and wealth
strata. Until a comparable series exists, the state is
`BLOCKED_NO_COMPARABLE_ANNUAL_ENERGY_USE_RELIABILITY_SERIES`.

## Cross-scale child-outcome validation

The official WHO/UNICEF JMP inequality files can validate WASH wealth gradients
and selected quality measures; they do not link those exposures to individual
child diarrhoea or LRI. Infection-linked validation requires authorized
DHS/MICS/LSMS child, household, biomarker, cluster, and survey-design files,
harmonized recall windows and outcome definitions, and national-to-survey
aggregation checks. Required falsification includes negative-control outcomes,
alternate recall windows, survey-round replication, and geographic-level
sensitivity. The current state is
`BLOCKED_CHILD_OUTCOME_MICRODATA_NOT_IN_JMP_WORKBOOK`.

## Source boundary

The implemented quality layer uses the official
[WHO/UNICEF JMP downloads index](https://washdata.org/data/downloads) and the
2025 world/stable-country workbooks. Their hashes are recorded in the run
manifest. No child infection microdata or energy-use records are inferred from
these files.
