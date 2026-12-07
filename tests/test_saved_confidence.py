"""Saving a mapping records how sure the AI was about the chosen match (0 to 100)."""

import csv
import io

from conftest import RECS_HEADER


def save(app_client, **fields):
    body = {"marked": "Successfully mapped", **fields}
    r = app_client.put("/api/mappings/ST/variable/age", json=body)
    assert r.status_code == 200
    return r.json()


def test_confidence_of_the_chosen_match_is_saved_and_exported(app_client, initialised_study):
    assert save(app_client, codebook_var="age")["confidence"] == "90"
    row = next(csv.DictReader(io.StringIO(app_client.get("/api/download/ST/mapping-csv").text)))
    assert row["confidence"] == "90"


def test_a_match_the_ai_did_not_suggest_has_no_confidence(app_client, initialised_study):
    assert save(app_client, codebook_var="height")["confidence"] is None


def test_confidence_is_looked_up_on_the_server_not_taken_from_the_request(app_client, initialised_study):
    assert save(app_client, codebook_var="age", confidence="100")["confidence"] == "90"


def test_patient_id_and_date_confidence_are_saved_too(app_client, initialised_study, tmp_path):
    (tmp_path / "input" / "ST" / "dataset_variables_with_PID_date_recommendations.csv").write_text(
        RECS_HEADER + "age,Age,\"['age']\",\"[0.1]\",\"['pid', 'other']\",\"[0.25, 0.6]\",\"['visit_date']\",\"[0.4]\"\n"
    )
    saved = save(app_client, codebook_var="age", patient_id_var="pid", date_var="visit_date")
    assert saved["patient_id_confidence"] == "75"
    assert saved["date_confidence"] == "60"


def test_a_damaged_suggestions_file_does_not_block_saving(app_client, initialised_study, tmp_path):
    (tmp_path / "input" / "ST" / "dataset_variables_with_PID_date_recommendations.csv").write_text(
        RECS_HEADER + "age,Age,\"['age']\",\"['not a number']\",[],[],[],[]\n"
    )
    assert save(app_client, codebook_var="age")["confidence"] is None
