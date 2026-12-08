"""Formula results carry no binary rounding noise, and refused formulas say why in plain words.

78.6 * 2.2046 is stored by the computer as 173.28155999999998. Results are rounded
to 15 significant digits, the same in the app, its preview and the exported script.
"""

import json

import pytest

from script_export_helpers import app_output, m, make_script, read_cells, run_script, setup_study

STUDY = "ROUNDING"
DATA = "wt,big,small,sum,id\n78.6,123456789012345,0.000123456789,0.1,1234567890123456\n"
MAPPINGS = [
    m("wt", "Weight lb", "Direct", "x * 2.2046", "float", "float"),
    m("big", "Big", "Direct", "x * 1", "float", "float"),
    m("small", "Small", "Direct", "x * 1", "float", "float"),
    m("sum", "Sum", "Direct", "x + 0.2", "float", "float"),
    m("id", "ID", "Direct", "x * 1", "float", "float"),
]


def test_app_and_script_give_the_rounded_result(tmp_path, monkeypatch):
    setup_study(tmp_path, monkeypatch, STUDY, DATA, MAPPINGS)
    app_frame, _ = app_output(STUDY)
    script = make_script(tmp_path, STUDY)
    out = tmp_path / "out.csv"

    result = run_script(script, "--input", tmp_path / "input" / STUDY / "example_data.csv", "--output", out)

    assert result.returncode == 0, result.stderr
    assert app_frame.to_dict("records") == read_cells(out).to_dict("records")
    row = app_frame.iloc[0]
    assert row["Weight lb"] == "173.28156"
    assert row["Sum"] == "0.3"
    # Every real digit is kept, up to the 15 a float holds.
    assert row["Big"] == "123456789012345.0"
    assert row["Small"] == "0.000123456789"
    # Whole numbers are never rounded: a 16-digit ID keeps its last digit.
    assert row["ID"] == "1234567890123456.0"


def test_preview_shows_the_rounded_result(app_client):
    r = app_client.post("/api/mappings/preview-transformation", json={
        "example_data": ["78.6"],
        "transformation_type": "Direct",
        "transformation_instructions": "x * 2.2046",
        "source_dtype": "float",
        "target_dtype": "float",
    })

    assert r.status_code == 200, r.text
    assert r.json()["preview"][0]["transformed"] == "173.28156"


def test_a_refused_formula_says_what_is_allowed(app_client):
    r = app_client.post("/api/mappings/validate-expression", json={"expression": "__import__('os')"})

    message = r.json()["message"]
    assert r.json()["valid"] is False
    assert "node" not in message.lower()
    assert "Call" not in message
    assert "+" in message and "x" in message


@pytest.mark.parametrize("formula", ["x ** 2", "+x", "y * 2", "x % 2"])
def test_every_refused_formula_message_is_plain(app_client, formula):
    r = app_client.post("/api/mappings/validate-expression", json={"expression": formula})

    message = r.json()["message"]
    assert r.json()["valid"] is False
    for jargon in ("Pow", "UAdd", "Mod", "Unary", "op ", "node", "permitted"):
        assert jargon not in message, message
