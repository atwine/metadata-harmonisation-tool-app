"""Errors are also written to a file in logs/, so a tester can send it. The file
holds the kind of error only, never its text (which can contain participant data)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

SECRET = "participant 4711 /home/lab/private/file.csv"


def test_a_failure_is_written_to_the_log_file_without_its_text(app_client, tmp_path):
    from core.errors import log_failure, server_error

    log_failure("transform read", RuntimeError(SECRET))
    server_error("/api/codebook/", ValueError(SECRET))
    text = (tmp_path / "logs" / "app.log").read_text(encoding="utf-8")
    assert "failure in transform read: RuntimeError" in text
    assert "500 on /api/codebook/: ValueError" in text
    assert SECRET not in text and "4711" not in text


def test_the_log_file_is_limited_in_size(app_client):
    import logging
    from logging.handlers import RotatingFileHandler

    handlers = [h for h in logging.getLogger("uvicorn.error").handlers if isinstance(h, RotatingFileHandler)]
    assert len(handlers) == 1
    assert 0 < handlers[0].maxBytes <= 5_000_000 and handlers[0].backupCount >= 1


def test_clearing_the_workspace_keeps_the_log_and_still_works(app_client, tmp_path):
    from core.errors import log_failure

    log_failure("before clear", RuntimeError("x"))
    assert app_client.post("/api/initialise/clear-workspace").status_code == 200
    assert (tmp_path / "logs" / "app.log").exists()


def test_the_unused_results_folder_is_not_created(app_client, tmp_path):
    assert not (tmp_path / "results").exists()


def test_a_crash_is_written_without_its_text_or_traceback(app_client, tmp_path):
    """The server logs an unexpected crash with its full traceback. The file gets the kind only."""
    import logging

    try:
        raise ValueError("could not convert string to float: '" + SECRET + "'")
    except ValueError:
        logging.getLogger("uvicorn.error").exception("Exception in ASGI application")
    text = (tmp_path / "logs" / "app.log").read_text(encoding="utf-8")
    assert "Exception in ASGI application: ValueError" in text
    assert "4711" not in text and "Traceback" not in text and "test_error_log_file" not in text
