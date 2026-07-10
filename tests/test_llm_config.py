import pandas as pd
import pytest

from topic_miner.llm import resolve_openai_model, synthesize_with_openai


def test_synthesis_skips_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert synthesize_with_openai(pd.DataFrame()) is None


def test_model_resolution_prefers_explicit_model(monkeypatch):
    monkeypatch.setenv("OPENAI_MODEL", "environment-model")
    assert resolve_openai_model("command-line-model") == "command-line-model"


def test_model_resolution_requires_explicit_configuration(monkeypatch):
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_MODEL"):
        resolve_openai_model(None)
