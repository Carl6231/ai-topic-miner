# AI Topic Miner

A minimal framework for using public country-year datasets to discover unusual empirical patterns and turn them into research-topic candidates.

This is not meant to prove causality. It is a screening system: it downloads data, normalizes indicators, runs several discovery algorithms, ranks candidate patterns, and optionally asks an LLM to convert the strongest patterns into research questions with evidence and caveats.

## Data sources in the MVP

The starter implementation uses two sources:

1. **World Bank WDI / Indicators API** as the primary country-year database.
2. **Our World in Data Grapher chart downloads** as an auxiliary source.

Data Commons, FAOSTAT, OECD, IMF, V-Dem, WID, and OpenAlex are intentionally left for phase 2. WHO GHE is used only by the isolated child infectious-mortality mainline below.

## Install

```bash
cd ai-topic-miner
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[llm,dev]"
```

The `llm` extra is optional. Without it, the system still produces CSV and Markdown reports.

## Run the MVP

```bash
python -m topic_miner.cli run-mvp --config config/indicators.yml
```

Equivalent step-by-step commands:

```bash
python -m topic_miner.cli fetch --config config/indicators.yml
python -m topic_miner.cli profile
python -m topic_miner.cli discover --config config/indicators.yml
python -m topic_miner.cli synthesize --config config/indicators.yml --limit 15
```

Outputs are written to:

```text
data/processed/observations.csv
reports/fetch_status.json
reports/method_status.json
reports/indicator_profile.csv
reports/candidates.csv
reports/top_candidates.md
reports/llm_synthesis.md  # only if OPENAI_API_KEY is set
```

`reports/fetch_status.json` records source-level success, empty, network, and
parsing states. A run with `"degraded": true` produced the available outputs,
but should not be interpreted as a complete acquisition of every configured
source.

`reports/method_status.json` records whether each discovery method completed
or was skipped because an optional dependency was unavailable.

## Optional LLM synthesis

Create a `.env` file or export environment variables:

```bash
export OPENAI_API_KEY="sk-..."
export OPENAI_MODEL="<supported-model-id>"
python -m topic_miner.cli synthesize --limit 15
```

When an API key is present, provide a model explicitly with `OPENAI_MODEL` or
the command's `--model` option. The core pipeline does not require an API key
or an LLM model configuration.

The LLM is used only after statistical screening. It receives the candidate evidence table and is instructed to generate structured research questions, mechanisms, methods, and caveats.

## Child infectious-mortality infrastructure screen

The focused WHO GHE + WDI mainline is isolated from the original MVP outputs:

```bash
python -m topic_miner.cli run-infectious-screen \
  --config config/infectious_child_mortality.yml
```

It builds annual 2000–2021 under-five diarrhoeal-disease and lower-respiratory-infection outcomes by summing the WHO GHE `Y0T1` and `Y1T4` age groups; malaria is retained as an optional outcome but is disabled by default. Safely managed water and sanitation form the WASH composite, while clean cooking and electricity form the household-energy composite. No missing endpoint is interpolated, and all labels are descriptive relative screens rather than causal findings.

Focused outputs are written under `data/processed/infectious_screen/` and `reports/infectious_screen/`. The latter includes acquisition status, coverage, trajectory summaries, threshold sensitivity, screening candidates, a machine-readable run manifest, and `RUN_REPORT.md`.

Verify the completed live-data artifacts independently with:

```bash
python scripts/verify_infectious_screen.py
```

Run the specification-locked advanced stability, transition-order, peer-benchmark,
selection-bias, and audited policy-event layer after the primary screen:

```bash
python -m topic_miner.cli run-infectious-advanced
python scripts/verify_infectious_advanced.py
```

The advanced command writes machine-readable diagnostics, four figures, a run
report, and a manuscript draft under `reports/infectious_advanced/`. Every
result remains ecological and associational; policy events have explicit
`BLOCKED_*` states when donor, first-stage, pretreatment-fit, or time-window
requirements fail.

Run the isolated innovation layer only after the advanced verifier passes:

```bash
python -m topic_miner.cli run-infectious-innovation \
  --config config/infectious_innovation.yml
python scripts/verify_infectious_innovation.py
```

This layer separates identifiable infrastructure order from gradual,
partial, ceiling, coverage-blocked, and measurement-sensitive trajectories;
constructs a fuzzy four-state transition panel; compares additive,
interaction, bottleneck, and two-dimensional smooth formulations using
country-grouped out-of-fold prediction; and validates WASH service quality and
stable-core wealth gradients with official WHO/UNICEF JMP workbooks. Empirical
sequence support is not a posterior probability, predictive interaction is not
causal synergy, and the value-of-information output is a research-priority
screen rather than a country performance ranking. Climate, household energy
reliability/use, infection-linked microdata, target-trial, and randomized-trial
extensions remain explicit `BLOCKED_*` states until their required data or
prospective studies exist.

The primary screen command also downloads the six official GHE country
workbooks in memory, confirms their `0-4` point estimates against the annual
OData construction after converting thousands to persons, records workbook
hashes, and does not persist the workbook bytes.
`python scripts/reconcile_ghe_xlsx_anchors.py` can rerun that gate independently.

## What the algorithms do

The MVP uses three discovery passes:

1. **Residual anomaly scan**: for every ordered pair of indicators, fit a simple model of outcome ~ driver + year and find countries whose residuals are persistently high or low.
2. **Decoupling scan**: find countries that improved on a welfare indicator while pressure indicators stayed flat or improved.
3. **Trajectory clustering**: cluster countries by multi-indicator changes over the analysis period and surface distinctive clusters.

These methods are designed to find prompts for investigation, not final conclusions.

## How to expand

Add indicators to `config/indicators.yml`. Keep each addition explicit: source, ID or slug, theme, role, direction, and unit.

Recommended expansion order:

1. Add more WDI indicators.
2. Add a Data Commons adapter for selected statistical variables.
3. Add WHO GHO and FAOSTAT adapters for health and food/agriculture questions.
4. Add OpenAlex only for novelty screening, not for country-year numeric analysis.

## Validation checklist

Before trusting a topic candidate:

- Confirm indicator definitions and units.
- Confirm `reports/fetch_status.json` is not degraded before treating a run as
  complete.
- Check coverage by country and year.
- Inspect whether aggregate regions were accidentally included.
- Verify outliers against the original source.
- Treat all relationships as descriptive unless a causal design is added.
- Run sensitivity checks with different years, indicators, and thresholds.
