"""Adding a study saves every file or none of them.

A refused upload must leave no study behind, and a name that is already
taken is refused before anything on disk changes.
"""

from pathlib import Path

VARIABLES = b"variable_name,description\nage,Age\nsex,Sex\n"
OTHER_VARIABLES = b"variable_name,description\nweight,Weight\n"
A_PDF = b"%PDF-1.4\n%fake but starts right\n"


def upload(client, name, variables=VARIABLES, example=None, pdf=None):
    files = {"variables_file": ("dataset_variables.csv", variables, "text/csv")}
    if example is not None:
        files["example_data_file"] = ("example_data.csv", example, "text/csv")
    if pdf is not None:
        files["context_pdf"] = ("context.pdf", pdf, "application/pdf")
    return client.post("/api/studies/upload", data={"study_title": name}, files=files)


def study_names(client):
    return [s["name"] for s in client.get("/api/studies/").json()]


def test_a_bad_pdf_leaves_no_study_behind(app_client, tmp_path):
    r = upload(app_client, "S1", pdf=b"this is not a pdf")

    assert r.status_code == 400
    assert "S1" not in study_names(app_client)
    assert not (tmp_path / "input" / "S1").exists()


def test_a_bad_pdf_message_is_plain(app_client):
    r = upload(app_client, "S1", pdf=b"this is not a pdf")

    assert "magic" not in r.json()["detail"].lower()
    assert "pdf" in r.json()["detail"].lower()


def test_a_good_upload_saves_every_file(app_client, tmp_path):
    r = upload(app_client, "S1", example=b"age,sex\n34,F\n", pdf=A_PDF)

    assert r.status_code == 200, r.text
    folder = tmp_path / "input" / "S1"
    assert sorted(p.name for p in folder.iterdir()) == ["context.pdf", "dataset_variables.csv", "example_data.csv"]
    assert (folder / "context.pdf").read_bytes() == A_PDF


def test_a_taken_name_is_refused_and_the_old_study_is_untouched(app_client, tmp_path):
    assert upload(app_client, "S1").status_code == 200
    before = (tmp_path / "input" / "S1" / "dataset_variables.csv").read_bytes()

    r = upload(app_client, "S1", variables=OTHER_VARIABLES)

    assert r.status_code == 409
    assert "already" in r.json()["detail"].lower()
    assert (tmp_path / "input" / "S1" / "dataset_variables.csv").read_bytes() == before


def test_a_taken_name_with_a_bad_pdf_leaves_the_old_study_untouched(app_client, tmp_path):
    assert upload(app_client, "S1").status_code == 200
    before = (tmp_path / "input" / "S1" / "dataset_variables.csv").read_bytes()

    upload(app_client, "S1", variables=OTHER_VARIABLES, pdf=b"not a pdf")

    assert (tmp_path / "input" / "S1" / "dataset_variables.csv").read_bytes() == before


def test_a_deleted_study_name_can_be_used_again(app_client):
    assert upload(app_client, "S1").status_code == 200
    assert app_client.delete("/api/studies/S1").status_code == 200

    assert upload(app_client, "S1", variables=OTHER_VARIABLES).status_code == 200


def test_no_temporary_folder_is_left_or_listed(app_client, tmp_path):
    upload(app_client, "S1", pdf=b"not a pdf")
    upload(app_client, "S2")

    assert study_names(app_client) == ["S2"]
    assert sorted(p.name for p in Path(tmp_path / "input").iterdir()) == ["S2"]


def test_a_name_differing_only_in_capitals_is_refused_and_names_the_existing_study(app_client, tmp_path):
    assert upload(app_client, "Cohort").status_code == 200

    r = upload(app_client, "cohort", variables=OTHER_VARIABLES)

    assert r.status_code == 409
    assert "Cohort" in r.json()["detail"]
    assert study_names(app_client) == ["Cohort"]


def test_a_name_starting_with_underscore_is_refused(app_client, tmp_path):
    # The study list hides such folders, so the study could never be seen or deleted.
    r = upload(app_client, "_hidden")

    assert r.status_code == 400
    assert not (tmp_path / "input" / "_hidden").exists()
