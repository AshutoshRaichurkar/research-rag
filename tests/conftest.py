import pytest

from research_rag import tracing


@pytest.fixture(autouse=True)
def traces_in_temp_folder(tmp_path, monkeypatch):
    """Every test writes its traces to a throwaway folder, never to data/traces/."""
    monkeypatch.setattr(tracing, "TRACES_FILE", tmp_path / "traces.jsonl")
