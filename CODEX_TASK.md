# Codex task: build an AI-assisted public-data research topic miner

## Objective

Implement and verify a minimal, reproducible Python project that downloads public country-year data, normalizes it into a single long table, runs discovery algorithms, and generates ranked research-topic candidates with evidence and caveats.

## Constraints

- Keep the MVP small and testable.
- Do not add a database server, web app, Airflow, or vector store yet.
- Use CSV files for outputs.
- Use World Bank WDI as the main source and OWID Grapher charts as the auxiliary source.
- Make LLM synthesis optional; the pipeline must run without an API key.
- Preserve evidence chains: every candidate must reference source, indicator IDs, countries, years, and method.
- Do not claim causal identification. Use language such as "pattern", "association", "candidate question", and "hypothesis".

## Required commands

Implement these commands:

```bash
python -m topic_miner.cli fetch --config config/indicators.yml
python -m topic_miner.cli profile
python -m topic_miner.cli discover --config config/indicators.yml
python -m topic_miner.cli synthesize --config config/indicators.yml --limit 15
python -m topic_miner.cli run-mvp --config config/indicators.yml
```

## Required outputs

```text
data/processed/observations.csv
reports/indicator_profile.csv
reports/candidates.csv
reports/top_candidates.md
reports/llm_synthesis.md  # only when OPENAI_API_KEY is set
```

## Acceptance criteria

1. `fetch` downloads WDI and OWID data, handles pagination, and writes normalized observations.
2. `profile` produces coverage stats by indicator.
3. `discover` produces non-empty candidate rows when enough data is available.
4. `synthesize` produces Markdown without an API key and uses OpenAI Responses API only when `OPENAI_API_KEY` is present.
5. Tests pass with `pytest`.
6. The README accurately describes install, run commands, outputs, and limitations.

## Suggested next improvements after MVP

- Add Data Commons source adapter.
- Add novelty search through OpenAlex.
- Add chart generation for top candidates.
- Add sensitivity analysis by year window and region.
- Add country metadata for regions and income groups.
