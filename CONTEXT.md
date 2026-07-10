# AI Topic Miner Context

## Purpose

AI Topic Miner converts publicly available country-year observations into
ranked descriptive research-question candidates. It screens for patterns and
does not identify causal effects.

## Core terms

- **Observation:** one normalized indicator value for one country code and
  year, retained in the raw processed table even when excluded from analysis.
- **Analysis country:** a real country eligible for analysis after aggregate
  filtering. Aggregates remain in raw observations for transparency.
- **Analysis window:** the configured inclusive year range. Candidate evidence
  must distinguish this requested window from years actually available.
- **Candidate:** a traceable output with indicator, country, year, method,
  evidence, and coverage fields.
- **Endpoint evidence:** a country-level comparison using observed values at
  available start and end years. Missing endpoints must be disclosed, never
  interpolated. For decoupling candidates, `evidence_year_range` names separate
  outcome and driver ranges when they differ, and `evidence_json` carries the
  country-level endpoint coverage.
- **Source status:** a reportable outcome for each fetch source, including
  success, cached success, empty result, and network or parsing failure.

## Frozen manuscript package

`reports/manuscript_package_v6/` is the authoritative Phase 13 package. Its
typology is a deterministic mapping from the frozen Phase 5 labels, not a new
numeric cutoff. The package must retain 138 main-analysis countries, with 62
low-pressure child survival gain cases, 61 pressure-intensive cases, and 15
transition or special cases. Zambia is supplementary-only unless a real manual
audit is added.

## Claim boundaries

Use descriptive language such as screening, pattern, association, typology,
and candidate case. Do not claim causation, strict decoupling, policy success,
or a reproducible transition pathway.
