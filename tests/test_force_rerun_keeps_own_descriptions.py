"""A run, forced or not, redoes the AI's descriptions but never replaces the researcher's own.

Before, ticking "Force re-run" rewrote every description, so "patient ID" from the
uploaded file became AI chatter such as "Patient identifier is already translated".
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from core import descriptions  # noqa: E402

UPLOADED = "variable_name,description\npt,patient ID\nwt,\nsbsmk,smoking status\n"


def run(tmp_path, monkeypatch, answer):
    monkeypatch.chdir(tmp_path)
    study = tmp_path / "input" / "ST"
    study.mkdir(parents=True, exist_ok=True)
    (study / "dataset_variables.csv").write_text(UPLOADED)
    descriptions._generate_study_descriptions("ST", lambda t: [0.0], lambda m: answer, "SYS", None)
    out = pd.read_csv(study / "dataset_variables_auto_completed.csv")
    return dict(zip(out.variable_name, out.description))


def test_a_rerun_keeps_descriptions_from_the_uploaded_file(tmp_path, monkeypatch):
    result = run(tmp_path, monkeypatch, answer="AI text")

    assert result["pt"] == "patient ID"
    assert result["sbsmk"] == "smoking status"


def test_a_rerun_writes_the_ai_descriptions_again(tmp_path, monkeypatch):
    run(tmp_path, monkeypatch, answer="first answer")

    result = run(tmp_path, monkeypatch, answer="second answer")

    assert result["wt"] == "*second answer"
