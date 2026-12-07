"""A value that is not in a lookup table is left empty. The report has to say so
(owner decision, 2026-12-07: warn and keep the counts, as the downloadable script does)."""

import io
import zipfile


def export(app_client, tmp_path, data, rule):
    (tmp_path / "input" / "ST" / "example_data.csv").write_text("age\n" + "\n".join(data) + "\n")
    body = {
        "codebook_var": "age",
        "marked": "Successfully mapped",
        "transformation_type": "Categorical",
        "transformation_instructions": rule,
        "source_dtype": "string",
        "target_dtype": "string",
    }
    assert app_client.put("/api/mappings/ST/variable/age", json=body).status_code == 200
    r = app_client.post("/api/download/transformed-data", json={"studies": ["ST"]})
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.content))
    return {name: z.read(name).decode() for name in z.namelist() if name.endswith(".txt")}


def test_values_missing_from_the_lookup_table_are_named_in_both_reports(app_client, initialised_study, tmp_path):
    reports = export(app_client, tmp_path, ["F", "S", "S", "N"], '{"F": "Former"}')
    assert len(reports) >= 2
    for name, text in reports.items():
        assert "3 value(s) of age are not in the lookup table and were left empty" in text, name
        assert '"S" (2 rows)' in text and '"N" (1 row)' in text, name


def test_the_counts_stay_as_they_were(app_client, initialised_study, tmp_path):
    reports = export(app_client, tmp_path, ["F", "S", "S", "N"], '{"F": "Former"}')
    assert any("- age: success=4, errors=0" in text for text in reports.values())


def test_no_warning_when_every_value_is_in_the_table(app_client, initialised_study, tmp_path):
    reports = export(app_client, tmp_path, ["F", "S"], '{"F": "Former", "S": "Smoker"}')
    assert all("not in the lookup table" not in text for text in reports.values())


def test_a_long_list_of_missing_values_is_cut_short(app_client, initialised_study, tmp_path):
    reports = export(app_client, tmp_path, ["v%d" % i for i in range(30)], '{"F": "Former"}')
    text = next(iter(reports.values()))
    assert '"v0" (1 row)' in text and '"v29"' not in text
    assert "and 20 more distinct value(s)" in text
