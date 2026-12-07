"""Audit item 9: limits on formulas, uploads, the context document and Initialise."""

import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from core.transformation_utils import direct_convert, validate_expression


def test_formula_cannot_build_a_huge_text(app_client):
    r = app_client.post("/api/mappings/validate-expression", json={"expression": "'A' * 300000000"})
    assert r.status_code == 200 and r.json()["valid"] is False


def test_text_repeat_over_the_limit_counts_as_an_error():
    with pytest.raises(ValueError):
        direct_convert("ab", "x * 2000000", "string", "string")


def test_ordinary_formulas_still_work():
    assert direct_convert("2", "x * 2.5 + 1", "float", "float") == 6.0
    assert direct_convert("ab", "'ID_' + x", "string", "string") == "ID_ab"
    assert direct_convert("ab", "x * 2", "string", "string") == "abab"
    assert validate_expression("-x / 3")[0] is True


@pytest.mark.parametrize("expression", ["x" + "+1" * 5000, "(" * 3000 + "x" + ")" * 3000])
def test_deeply_nested_formula_is_refused_not_crashed(expression):
    valid, message = validate_expression(expression)
    assert valid is False and message


@pytest.mark.parametrize(
    "path,body",
    [
        ("/api/mappings/validate-expression", {"expression": "x" * 501}),
        (
            "/api/mappings/preview-transformation",
            {"example_data": ["1"], "transformation_type": "Direct", "transformation_instructions": "x" * 10_001},
        ),
        (
            "/api/mappings/preview-transformation",
            {"example_data": ["1"] * 5001, "transformation_type": "Direct", "transformation_instructions": "x"},
        ),
        (
            "/api/initialise/run",
            {"ai_config": {"chat": {"provider": "ollama", "model": "x"}}, "init_prompt": "A" * 2001},
        ),
        ("/api/ai-config/test", {"chat": {"provider": "ollama", "model": "x" * 301}}),
        ("/api/ai-config/test", {"chat": {"provider": "vllm", "model": "x", "base_url": "http://a/" + "b" * 2100}}),
    ],
)
def test_oversized_request_fields_are_refused(app_client, path, body):
    assert app_client.post(path, json=body).status_code == 422


def test_upload_over_the_limit_is_refused_without_reading_it_all(app_client, monkeypatch):
    from storage import files

    read = []
    real = files.UploadFile.read

    async def counting_read(self, size=-1):
        chunk = await real(self, size)
        read.append((size, len(chunk)))
        return chunk

    monkeypatch.setattr(files.UploadFile, "read", counting_read)
    big = b"variable_name,description\n" + b"a,b\n" * (3 * 1024 * 1024)  # 12 MB
    r = app_client.post("/api/codebook/upload", files={"file": ("c.csv", big, "text/csv")})
    assert r.status_code == 400 and "10 MB" in r.json()["detail"]
    assert all(size > 0 for size, _ in read), "the file was read in one go"
    assert sum(n for _, n in read) < len(big)


def test_upload_under_the_limit_still_works(app_client):
    r = app_client.post(
        "/api/codebook/upload", files={"file": ("c.csv", b"variable_name,description\nage,Age\n", "text/csv")}
    )
    assert r.status_code == 200 and r.json()["row_count"] == 1


def test_context_text_is_cut_to_the_limit(tmp_path, monkeypatch):
    from core import recommendations

    monkeypatch.chdir(tmp_path)
    study = tmp_path / "input" / "ST"
    study.mkdir(parents=True)
    (study / "context.pdf").write_bytes(b"%PDF-fake")
    monkeypatch.setattr("pdfminer.high_level.extract_text", lambda *a, **k: "word " * 1_000_000)
    recommendations.convert_pdf_to_txt()
    text = (study / "context.txt").read_text(encoding="utf-8")
    assert len(text) == recommendations.MAX_CONTEXT_CHARS
    assert len(recommendations.split_text(text)) <= recommendations.MAX_CONTEXT_CHARS // 1000 + 1000


def test_second_initialise_is_refused_while_one_runs(app_client, monkeypatch):
    from routers import initialise

    started, release = threading.Event(), threading.Event()

    def slow_pdf():
        started.set()
        release.wait(20)

    monkeypatch.setattr(initialise, "_run_pdf_conversion", slow_pdf)
    monkeypatch.setattr(initialise, "_run_descriptions", lambda *a: None)
    monkeypatch.setattr(initialise, "_run_embeddings", lambda *a: None)
    monkeypatch.setattr(initialise, "_run_recommendations", lambda *a: None)
    monkeypatch.setattr(initialise, "_run_pid_date", lambda *a: None)
    body = {"ai_config": {"chat": {"provider": "ollama", "model": "x"}}}
    first = {}

    def run_first():
        first["r"] = app_client.post("/api/initialise/run", json=body)

    t = threading.Thread(target=run_first)
    t.start()
    assert started.wait(20)
    second = app_client.post("/api/initialise/run", json=body)
    release.set()
    t.join(30)
    assert second.status_code == 409
    assert '"complete"' in first["r"].text
    third = app_client.post("/api/initialise/run", json=body)
    assert third.status_code == 200 and '"complete"' in third.text


@pytest.mark.parametrize("expression", ["b'a' * 999999999", "x * True", "None", "..."])
def test_only_numbers_and_text_are_allowed_in_a_formula(expression):
    valid, _ = validate_expression(expression)
    assert valid is False


def test_preview_does_not_send_back_huge_values(app_client):
    r = app_client.post(
        "/api/mappings/preview-transformation",
        json={
            "example_data": ["a"] * 50,
            "transformation_type": "Direct",
            "transformation_instructions": "x * 900000",
            "source_dtype": "string",
            "target_dtype": "string",
        },
    )
    assert r.status_code == 200 and len(r.content) < 200_000


def test_initialise_stays_locked_until_its_work_has_really_stopped(monkeypatch):
    """Closing the browser tab ends the stream, but the step that is running carries on
    in the background. A second run must wait for it."""
    import asyncio

    from models.schemas import InitialiseRequest
    from routers import initialise

    started, release = threading.Event(), threading.Event()

    def slow_pdf():
        started.set()
        release.wait(20)

    monkeypatch.setattr(initialise, "_run_pdf_conversion", slow_pdf)
    body = InitialiseRequest(ai_config={"chat": {"provider": "ollama", "model": "x"}})

    async def scenario():
        stream = initialise.locked_event_stream(body)
        await stream.__anext__()  # "Converting PDFs..." has been sent
        task = asyncio.ensure_future(stream.__anext__())
        while not started.is_set():
            await asyncio.sleep(0.01)
        task.cancel()  # the browser went away
        await asyncio.gather(task, return_exceptions=True)
        await stream.aclose()
        held_while_working = initialise._RUN_LOCK.locked()
        release.set()
        for _ in range(500):
            if not initialise._RUN_LOCK.locked():
                break
            await asyncio.sleep(0.01)
        return held_while_working, initialise._RUN_LOCK.locked()

    held_while_working, held_after = asyncio.run(scenario())
    assert held_while_working is True
    assert held_after is False
