"""Initialise warns when the embedding model gives different texts the same fingerprint.

Seen on a real Ollama install (nomic-embed-text, Ollama 0.15.1): every text with
the same number of words came back with the same vector, so "Date" and "Time"
were identical and the suggestions were close to random. A working model never
does that, so the app now says so instead of carrying on silently.
"""

import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from core import recommendations  # noqa: E402
from routers import initialise  # noqa: E402

CODEBOOK = "variable_name,description\ndate,Date\ntime,Time\nweight,Body Weight\n"
STUDY = "variable_name,description\nwt,Weight\nvisit,Visit Date\n"


class FakeWrapper:
    def __init__(self, embed):
        self.generate_embedding = embed


def workspace(tmp_path, monkeypatch, embed):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "input" / "S1").mkdir(parents=True)
    (tmp_path / "input" / "target_variables.csv").write_text(CODEBOOK)
    (tmp_path / "input" / "S1" / "dataset_variables_auto_completed.csv").write_text(STUDY)
    import core.ai_provider
    monkeypatch.setattr(core.ai_provider, "AIProviderWrapper", lambda cfg: FakeWrapper(embed))


def by_word_count(text):
    return [float(len(text.split())), 1.0]


def by_text(text):
    return [float(sum(map(ord, text))), float(len(text))]


def test_a_model_that_ignores_the_words_is_reported(tmp_path, monkeypatch):
    workspace(tmp_path, monkeypatch, by_word_count)

    shared = recommendations.get_embeddings(ai_config=None, force_rerun=True)

    assert shared > 0


def test_a_working_model_reports_nothing(tmp_path, monkeypatch):
    workspace(tmp_path, monkeypatch, by_text)

    assert recommendations.get_embeddings(ai_config=None, force_rerun=True) == 0


def test_repeated_text_is_not_counted(tmp_path, monkeypatch):
    workspace(tmp_path, monkeypatch, by_text)
    (tmp_path / "input" / "S1" / "dataset_variables_auto_completed.csv").write_text(
        "variable_name,description\nwt,Weight\nweight,Weight\n"
    )

    assert recommendations.get_embeddings(ai_config=None, force_rerun=True) == 0


def run_stream(monkeypatch, shared):
    for name in ("_run_pdf_conversion", "_run_descriptions", "_run_recommendations", "_run_pid_date"):
        monkeypatch.setattr(initialise, name, lambda *a: None)
    monkeypatch.setattr(initialise, "_run_embeddings", lambda *a: shared)

    async def in_thread(fn, *args):
        return fn(*args)

    async def collect():
        body = type("B", (), {"ai_config": None, "init_prompt": "", "force_rerun": False})()
        return [json.loads(e[len("data: "):]) async for e in initialise._run_phases(body, in_thread)]

    return asyncio.run(collect())


def test_the_initialise_log_shows_a_warning(monkeypatch):
    events = run_stream(monkeypatch, shared=14)

    warnings = [e for e in events if e["status"] == "warning"]
    assert len(warnings) == 1
    assert warnings[0]["step"] == "embeddings"
    assert "14" in warnings[0]["message"]
    assert events[-1] == {"step": "complete", "status": "done", "message": "Recommendation engine finished."}


@pytest.mark.parametrize("shared", [0, None])
def test_no_warning_when_nothing_is_shared(monkeypatch, shared):
    events = run_stream(monkeypatch, shared=shared)

    assert not [e for e in events if e["status"] == "warning"]


def by_text_ignoring_case_and_spaces(text):
    return by_text(text.strip().lower())


def test_texts_differing_only_in_case_or_spaces_are_not_counted(tmp_path, monkeypatch):
    # Some healthy models ignore capitals and edge spaces, and the sample codebook has
    # "Pneumonia " with a trailing space: that must not set off the warning.
    workspace(tmp_path, monkeypatch, by_text_ignoring_case_and_spaces)
    (tmp_path / "input" / "target_variables.csv").write_text(
        "variable_name,description\npneumonia,Pneumonia \nage,Age\n"
    )
    (tmp_path / "input" / "S1" / "dataset_variables_auto_completed.csv").write_text(
        "variable_name,description\npneu,Pneumonia\nAGE,age\n"
    )

    assert recommendations.get_embeddings(ai_config=None, force_rerun=True) == 0
