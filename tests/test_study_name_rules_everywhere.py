"""A study name means the same study in every route, ignoring capitals, as it does at upload.
Names a computer cannot use for a folder are refused with a clear message.

Before, upload treated Cohort and cohort as one study but delete, mappings and
downloads compared exact names: deleting "st" left study ST's mapping rows behind,
and a later study named ST inherited them.
"""

import pytest

VARIABLES = b"variable_name,description\nage,Age\n"


def mark_age_mapped(app_client):
    body = {
        "codebook_var": "age",
        "marked": "Successfully mapped",
        "transformation_type": "Direct",
        "transformation_instructions": "x",
        "source_dtype": "float",
        "target_dtype": "float",
    }
    assert app_client.put("/api/mappings/ST/variable/age", json=body).status_code == 200


def test_delete_with_other_capitals_removes_the_study_and_its_mappings(app_client, initialised_study, tmp_path):
    mark_age_mapped(app_client)

    r = app_client.delete("/api/studies/st")

    assert r.status_code == 200
    assert not (tmp_path / "input" / "ST").exists()
    # A new study with the same name starts clean, not with the old mappings.
    upload = app_client.post(
        "/api/studies/upload",
        data={"study_title": "ST"},
        files={"variables_file": ("dataset_variables.csv", VARIABLES, "text/csv")},
    )
    assert upload.status_code == 200, upload.text
    assert app_client.get("/api/mappings/ST/audit").json()["records"] == []


def test_mapping_routes_with_other_capitals_reach_the_same_study(app_client, initialised_study):
    mark_age_mapped(app_client)

    lower = app_client.get("/api/mappings/st/variable/age")

    assert lower.status_code == 200, lower.text
    assert lower.json()["existing_mapping"]["marked"] == "Successfully mapped"


def test_downloads_with_other_capitals_reach_the_same_study(app_client, initialised_study):
    mark_age_mapped(app_client)

    script = app_client.get("/api/download/st/script")
    mapping_csv = app_client.get("/api/download/st/mapping-csv")

    assert script.status_code == 200, script.text
    assert mapping_csv.status_code == 200, mapping_csv.text
    assert "Successfully mapped" in mapping_csv.text


@pytest.mark.parametrize("name", ["CON", "nul", "Com1", "LPT9", "aux", "COM¹", "lpt³"])
def test_reserved_device_names_are_refused_clearly(app_client, tmp_path, name):
    r = app_client.post(
        "/api/studies/upload",
        data={"study_title": name},
        files={"variables_file": ("dataset_variables.csv", VARIABLES, "text/csv")},
    )

    assert r.status_code == 400
    assert "name" in r.json()["detail"].lower()
    input_dir = tmp_path / "input"
    assert not input_dir.exists() or not any(input_dir.iterdir())


def test_a_very_long_name_is_refused_clearly(app_client):
    r = app_client.post(
        "/api/studies/upload",
        data={"study_title": "a" * 101},
        files={"variables_file": ("dataset_variables.csv", VARIABLES, "text/csv")},
    )

    assert r.status_code == 400
    assert "100" in r.json()["detail"]


def test_a_name_of_100_characters_is_accepted(app_client):
    r = app_client.post(
        "/api/studies/upload",
        data={"study_title": "a" * 100},
        files={"variables_file": ("dataset_variables.csv", VARIABLES, "text/csv")},
    )

    assert r.status_code == 200, r.text


def test_a_file_in_input_is_never_treated_as_a_study(app_client, tmp_path):
    (tmp_path / "input").mkdir(exist_ok=True)
    (tmp_path / "input" / "README").write_text("not a study")

    r = app_client.delete("/api/studies/readme")

    assert r.status_code == 200
    assert (tmp_path / "input" / "README").exists()


def _case_sensitive(folder):
    probe = folder / "CaseProbe"
    probe.mkdir()
    try:
        return not (folder / "caseprobe").exists()
    finally:
        probe.rmdir()


def test_an_exact_name_wins_over_a_different_spelling(app_client, tmp_path):
    # Older versions allowed Cohort and cohort side by side on Linux. Deleting one
    # must never remove the other.
    root = tmp_path / "input"
    root.mkdir(exist_ok=True)
    if not _case_sensitive(root):
        pytest.skip("this file system ignores capitals, so the two folders cannot both exist")
    for name in ("Cohort", "cohort"):
        (root / name).mkdir()
        (root / name / "dataset_variables.csv").write_text("variable_name,description\nage,Age\n")

    assert app_client.delete("/api/studies/cohort").status_code == 200

    assert (root / "Cohort").exists()
    assert not (root / "cohort").exists()


def test_afpo_gaps_are_logged_under_the_study_as_its_folder_is_spelt(app_client, initialised_study, tmp_path):
    r = app_client.post("/api/afpo/lookup", json={"study": "st", "variable_name": "eth", "values": ["Martian"]})
    assert r.status_code == 200, r.text

    assert app_client.delete("/api/studies/ST").status_code == 200

    from storage import db
    with db.get_connection() as conn:
        left = conn.execute("SELECT COUNT(*) FROM afpo_gaps WHERE lower(study) = 'st'").fetchone()[0]
    assert left == 0
