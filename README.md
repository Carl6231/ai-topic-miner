# AI Topic Miner

A minimal framework for using public country-year datasets to discover unusual empirical patterns and turn them into research-topic candidates.

This is not meant to prove causality. It is a screening system: it downloads data, normalizes indicators, runs several discovery algorithms, ranks candidate patterns, and optionally asks an LLM to convert the strongest patterns into research questions with evidence and caveats.

## Data sources in the MVP

The starter implementation uses two sources:

1. **World Bank WDI / Indicators API** as the primary country-year database.
2. **Our World in Data Grapher chart downloads** as an auxiliary source.

Data Commons, WHO, FAOSTAT, OECD, IMF, V-Dem, WID, and OpenAlex are intentionally left for phase 2. The first goal is to make the pipeline reproducible before expanding source coverage.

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
