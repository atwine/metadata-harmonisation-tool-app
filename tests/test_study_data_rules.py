"""Audit items 7 and 14: study folders, unknown variables and the record of AfPO terms sent to GitHub."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


def test_saving_a_mapping_for_a_variable_the_study_does_not_have_is_refused(app_client, initialised_study):
    r = app_client.put("/api/mappings/ST/variable/not_a_real_variable", json={"marked": "To do"})
    assert r.status_code == 404
    names = [m["study_var"] for m in app_client.get("/api/mappings/ST").json()["records"]]
    assert names == ["age"]


def test_saving_a_mapping_for_a_real_variable_still_works(app_client, initialised_study):
    r = app_client.put("/api/mappings/ST/variable/age", json={"codebook_var": "age", "marked": "Successfully mapped"})
    assert r.status_code == 200 and r.json()["marked"] == "Successfully mapped"


def add_gap(study, term, submitted):
    from storage import db

    with db.get_connection() as conn:
        conn.execute(
            "INSERT INTO afpo_gaps (timestamp, study, variable_name, unmatched_value, submitted_to_github) VALUES (?,?,?,?,?)",
            ("t", study, "eth", term, submitted),
        )


def gaps():
    from storage import db

    with db.get_connection() as conn:
        return sorted(r[0] for r in conn.execute("SELECT unmatched_value FROM afpo_gaps"))


def test_deleting_a_study_keeps_the_record_of_terms_already_sent_to_github(app_client, initialised_study):
    add_gap("ST", "sent-term", 1)
    add_gap("ST", "local-term", 0)
    assert app_client.delete("/api/studies/ST").status_code == 200
    assert gaps() == ["sent-term"]
    assert app_client.get("/api/studies/").json() == []


def test_deleting_a_study_leaves_look_alike_folders_alone(app_client, initialised_study, tmp_path):
    for name in ["input_backup", "inputST"]:
        (tmp_path / name).mkdir()
        (tmp_path / name / "keep.txt").write_text("x")
    for name in ["ST", "../input_backup", "..%2Finput_backup", "input_backup"]:
        app_client.delete(f"/api/studies/{name}")
    assert (tmp_path / "input_backup" / "keep.txt").exists()
    assert (tmp_path / "inputST" / "keep.txt").exists()
    assert (tmp_path / "input").is_dir() and not (tmp_path / "input" / "ST").exists()


@pytest.mark.parametrize("name", ["..", ".", "/", "...", "   "])
def test_names_that_would_point_at_the_input_folder_itself_are_refused(name):
    from storage.files import sanitise_study_name

    with pytest.raises(ValueError):
        sanitise_study_name(name)
