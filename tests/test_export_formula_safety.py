"""Audit item 8: text in the mapping files cannot run as a spreadsheet formula.
The participant data files are left exactly as they are (owner decision, 2026-12-07)."""

import csv
import io
import zipfile

FORMULA_NOTE = "=cmd|' /C calc'!A0"


def save(app_client, **fields):
    body = {
        "codebook_var": "age",
        "marked": "Successfully mapped",
        "transformation_type": "Direct",
        "transformation_instructions": "x",
        "source_dtype": "float",
        "target_dtype": "float",
        **fields,
    }
    assert app_client.put("/api/mappings/ST/variable/age", json=body).status_code == 200


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_formula_in_a_note_is_neutralised_in_the_mapping_csv(app_client, initialised_study):
    save(app_client, notes=FORMULA_NOTE)
    row = rows(app_client.get("/api/download/ST/mapping-csv").text)[0]
    assert row["notes"] == "'" + FORMULA_NOTE


def test_ordinary_text_and_numbers_are_left_alone(app_client, initialised_study):
    save(app_client, notes="-5", transformation_instructions="x * 2")
    row = rows(app_client.get("/api/download/ST/mapping-csv").text)[0]
    assert row["notes"] == "-5"
    assert row["transformation_instructions"] == "x * 2"
    assert row["study_var"] == "age" and row["marked"] == "Successfully mapped"


def test_every_formula_start_character_is_covered(app_client, initialised_study):
    for start in ["=", "+", "-", "@", "\t=", "\r="]:
        save(app_client, notes=f"{start}SUM(A1:A9)")
        row = rows(app_client.get("/api/download/ST/mapping-csv").text)[0]
        assert row["notes"].startswith("'"), repr(start)


def test_zip_neutralises_the_mapping_summary_but_not_the_data(app_client, initialised_study, tmp_path):
    (tmp_path / "input" / "ST" / "example_data.csv").write_text('age,remark\n34,"=1+1"\n51,ok\n')
    save(app_client, transformation_instructions="-x")
    r = app_client.post("/api/download/transformed-data", json={"studies": ["ST"]})
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.content))
    summary = rows(z.read("ST/mapping_summary.csv").decode())[0]
    assert summary["transformation_instructions"] == "'-x"
    original = rows(z.read("ST/original_data.csv").decode())
    assert original[0]["remark"] == "=1+1", "participant data must not be changed"
    transformed = rows(z.read("ST/ST_transformed.csv").decode())
    assert [r["age"] for r in transformed] == ["-34.0", "-51.0"]
