"""Known access failures, tracked until each fix lands (see ACCESS-AUDIT.md).

Each entry is marked xfail(strict=True): when a fix makes the test pass, the
run fails until the entry is deleted from KNOWN_FAILURES, so the list shrinks
with every fix and an empty dictionary means every access test is green.
"""

import pytest

REASONS = {
    "F1": "F1: API published beyond this computer (ACCESS-AUDIT.md)",
    "F2": "F2: no Origin check on state-changing requests (ACCESS-AUDIT.md)",
    "F3": "F3: no Host check, DNS rebinding possible (ACCESS-AUDIT.md)",
}

# test name (as pytest reports it, without the file) -> finding
KNOWN_FAILURES = {
}


def pytest_collection_modifyitems(items):
    for item in items:
        finding = KNOWN_FAILURES.get(item.name)
        if finding:
            item.add_marker(pytest.mark.xfail(strict=True, reason=REASONS[finding]))


@pytest.fixture
def app_client(tmp_path, monkeypatch):
    """The real app in a throwaway folder, called the way the local pages call it."""
    import sys
    from pathlib import Path

    from fastapi.testclient import TestClient

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
    import main

    async def no_refresh():
        return None

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(main, "refresh_ontology", no_refresh)
    with TestClient(main.app, base_url="http://localhost:8000", headers={"origin": "http://localhost:8080"}) as c:
        yield c


RECS_HEADER = (
    "variable_name,description,target_recommendations,target_distances,"
    "PID_recommendations,PID_distances,date_recommendations,date_distances\n"
)


@pytest.fixture
def initialised_study(app_client, tmp_path):
    """A study called ST with one variable, age, as it looks after Initialise."""
    study = tmp_path / "input" / "ST"
    study.mkdir(parents=True)
    (study / "dataset_variables.csv").write_text("variable_name,description\nage,Age\n")
    (study / "example_data.csv").write_text("age\n34\n51\n")
    (study / "dataset_variables_with_PID_date_recommendations.csv").write_text(
        RECS_HEADER + "age,Age,\"['age']\",\"[0.1]\",\"[]\",\"[]\",\"[]\",\"[]\"\n"
    )
    (tmp_path / "input" / "target_variables.csv").write_text("variable_name,description,dType\nage,Age,float\n")
    return "ST"
