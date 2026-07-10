from __future__ import annotations

import os
from pathlib import Path

import pandas as pd


DEFAULT_INSTRUCTIONS = """You transform statistically screened public-data patterns into cautious, testable research-topic candidates. You do not claim causality. You preserve evidence chains."""


def _read_prompt(path: str | Path | None) -> str:
    if path is None:
        return DEFAULT_INSTRUCTIONS
    p = Path(path)
    if not p.exists():
        return DEFAULT_INSTRUCTIONS
    return p.read_text(encoding="utf-8")


def build_llm_input(candidates: pd.DataFrame, limit: int = 15) -> str:
    cols = [
        "candidate_id",
        "candidate_type",
        "title_seed",
        "score",
        "themes",
        "method",
        "n_obs",
        "n_countries",
        "evidence_json",
        "caveats",
    ]
    available = [c for c in cols if c in candidates.columns]
    subset = candidates.head(limit)[available].copy()
    return subset.to_json(orient="records", force_ascii=False, indent=2)


def resolve_openai_model(model: str | None = None) -> str:
    selected = model or os.environ.get("OPENAI_MODEL")
    if not selected:
        raise RuntimeError("Set OPENAI_MODEL or pass --model to enable LLM synthesis.")
    return selected


def synthesize_with_openai(
    candidates: pd.DataFrame,
    limit: int = 15,
    model: str | None = None,
    prompt_path: str | Path | None = "prompts/synthesize_topic.md",
) -> str | None:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("Install optional dependency with `pip install -e .[llm]` to use LLM synthesis.") from exc

    model = resolve_openai_model(model)
    client = OpenAI(api_key=api_key)
    instructions = _read_prompt(prompt_path)
    user_input = (
        "Below are statistically screened topic candidates. Return a structured Markdown memo. "
        "Do not invent evidence beyond the JSON.\n\n"
        + build_llm_input(candidates, limit=limit)
    )
    response = client.responses.create(
        model=model,
        instructions=instructions,
        input=user_input,
    )
    return response.output_text
