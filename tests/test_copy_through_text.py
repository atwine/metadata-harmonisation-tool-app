"""A text variable mapped with no transformation must not be exported empty.

Found on 2026-12-07 with the bundled CH_SIB sample: `pt` (values such as
FAKE2190) mapped to `patient_id` and saved without opening the Transformation
section. The page saves both types as "float", its default, and the export
then blanked every value while the report said success=10, errors=0.
"""

from script_export_helpers import app_output, m, setup_study

STUDY = "COPY_STUDY"
IDS = ["FAKE2190", "FAKE5126", "FAKE0001"]
DATA = "pt\n" + "\n".join(IDS) + "\n"
# What the Map Studies page saves when the Transformation section is never opened.
UNTOUCHED = [m("pt", "patient_id", None, None, "float", "float")]


def test_text_copied_through_keeps_its_values(tmp_path, monkeypatch):
    setup_study(tmp_path, monkeypatch, STUDY, DATA, UNTOUCHED)
    frame, _ = app_output(STUDY)
    assert list(frame["patient_id"]) == IDS


def test_blanked_value_is_never_counted_as_success(tmp_path, monkeypatch):
    setup_study(tmp_path, monkeypatch, STUDY, DATA, UNTOUCHED)
    frame, counts = app_output(STUDY)
    blanked = sum(1 for v in frame["patient_id"] if v == "")
    successes, errors = counts["pt"]
    assert errors == blanked
    assert successes == len(IDS) - blanked
