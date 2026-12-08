"""A formula the app refuses gives no value in the exported script either.

The app accepts only numbers and text as constants (no True, False, None or
bytes). The script used to accept them, so `x + True` gave 6 in the script and
an error in the app.
"""

import json

from script_export_helpers import app_output, m, make_script, read_cells, run_script, setup_study

STUDY = "RULES"
DATA = "a,b,c,d,e\n5,5,5,5,5\n"
MAPPINGS = [
    m("a", "A", "Direct", "x + True", "integer", "integer"),
    m("b", "B", "Direct", "x * False", "integer", "integer"),
    m("c", "C", "Direct", "x + None", "integer", "integer"),
    m("d", "D", "Direct", "x * b'ab'", "integer", "string"),
    m("e", "E", "Direct", "x * 2", "integer", "integer"),
]


def test_script_refuses_the_same_formulas_as_the_app(tmp_path, monkeypatch):
    setup_study(tmp_path, monkeypatch, STUDY, DATA, MAPPINGS)
    app_frame, app_counts = app_output(STUDY)
    script = make_script(tmp_path, STUDY)
    out = tmp_path / "out.csv"

    result = run_script(script, "--input", tmp_path / "input" / STUDY / "example_data.csv", "--output", out)

    assert result.returncode == 0, result.stderr
    script_frame = read_cells(out)
    assert script_frame.to_dict("records") == app_frame.to_dict("records")
    report = json.loads((tmp_path / "out_report.json").read_text(encoding="utf-8"))
    assert {x["variable"]: (x["successes"], x["errors"]) for x in report["metrics"]} == app_counts
    assert app_counts["a"] == (0, 1)
    assert app_counts["e"] == (1, 0)
