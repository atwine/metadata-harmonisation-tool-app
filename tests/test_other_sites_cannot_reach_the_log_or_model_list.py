"""Three leads from the 0.8.26 security audit: a failed start-up writing its traceback to the
log file, another website writing text into the log file through a WebSocket handshake, and
another website holding the app's worker threads by asking it to list models."""

import logging
import sys
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "backend"))

SECRET = "participant 4711"
OTHER_SITE = {"origin": "https://other.example"}


def log_text(tmp_path) -> str:
    return (tmp_path / "logs" / "app.log").read_text(encoding="utf-8")


def test_a_traceback_sent_as_plain_text_is_not_written(app_client, tmp_path):
    """On a failed start-up the server library logs the whole traceback as an ordinary message."""
    try:
        raise RuntimeError(SECRET)
    except RuntimeError:
        logging.getLogger("uvicorn.error").error(traceback.format_exc())
    text = log_text(tmp_path)
    assert "RuntimeError" in text
    assert "4711" not in text and "Traceback" not in text and 'File "' not in text


def test_routine_lines_are_not_written_so_a_web_page_cannot_fill_the_file(app_client, tmp_path, monkeypatch):
    """The server library logs every WebSocket attempt, with the address asked for, as routine."""
    monkeypatch.setattr(logging.getLogger("uvicorn.error"), "level", logging.INFO)  # as the real server sets it
    logging.getLogger("uvicorn.error").info('%s - "WebSocket %s" 403', "127.0.0.1:5", "/x?note=" + SECRET)
    assert "4711" not in log_text(tmp_path) and "WebSocket" not in log_text(tmp_path)


def test_websockets_are_switched_off_where_the_server_is_started():
    assert 'ws="none"' in (REPO / "run_backend.py").read_text(encoding="utf-8")
    assert '"--ws", "none"' in (REPO / "backend" / "Dockerfile").read_text(encoding="utf-8")


def test_another_website_cannot_ask_for_the_model_list(app_client, monkeypatch):
    from routers import ai_config

    asked = []
    monkeypatch.setattr(ai_config, "ollama_client", lambda base_url: asked.append(base_url))
    url = "/api/ai-config/models?provider=ollama&base_url=http://slow.example"
    assert app_client.get(url, headers=OTHER_SITE).status_code == 405
    assert app_client.post(url, headers=OTHER_SITE).status_code == 403
    assert asked == []


def test_the_app_itself_can_still_list_models(app_client, monkeypatch):
    from routers import ai_config

    class Server:
        def list(self):
            return {"models": [{"model": "llama3.2:3b"}]}

    monkeypatch.setattr(ai_config, "ollama_client", lambda base_url: Server())
    r = app_client.post("/api/ai-config/models?provider=ollama")
    assert r.status_code == 200 and r.json() == {"models": ["llama3.2:3b"]}


def test_a_refused_websocket_attempt_writes_nothing(app_client, tmp_path):
    """With WebSockets off the server warns twice per attempt; a web page could repeat that
    until the real lines are pushed out of the file."""
    log = logging.getLogger("uvicorn.error")
    log.warning("Unsupported upgrade request.")
    log.warning("No supported WebSocket library detected. Please use \"pip install 'uvicorn[standard]'\".")
    log.warning("a real warning")
    text = log_text(tmp_path)
    assert "upgrade" not in text and "WebSocket" not in text and "a real warning" in text
