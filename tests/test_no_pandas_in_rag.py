"""The RAG scripts must run on machines where pandas is blocked, and must import what they use."""
from pathlib import Path

from eval import rag_pipeline

ROOT = Path(__file__).resolve().parents[1]


def test_rag_scripts_do_not_import_pandas():
    for name in ("eval/rag_pipeline.py", "eval/baseline_llm_alone.py"):
        assert "import pandas" not in (ROOT / name).read_text(encoding="utf-8"), name


def test_applies_on_uses_an_imported_date():
    assert hasattr(rag_pipeline, "date")
    article = {"valid_from": "1990-01-01", "valid_to": None}
    assert rag_pipeline.applies_on(article, None) is True          # default date: today
    assert rag_pipeline.applies_on(article, "1985-01-01") is False
