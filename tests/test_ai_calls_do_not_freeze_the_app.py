"""While the app waits for a slow AI server, every other page keeps working.
(A website open in the same browser can make the app ask a slow address for its models.)"""

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from routers import ai_config  # noqa: E402


class SlowServer:
    def list(self):
        time.sleep(1.5)
        return {"models": []}


def seconds_for_another_page_while_waiting(app_client, start_slow_call) -> float:
    waiting = threading.Thread(target=start_slow_call)
    waiting.start()
    time.sleep(0.3)
    started = time.monotonic()
    assert app_client.get("/api/ai-config/providers").status_code == 200
    took = time.monotonic() - started
    waiting.join()
    return took


def test_listing_models_does_not_hold_up_other_requests(app_client, monkeypatch):
    monkeypatch.setattr(ai_config, "ollama_client", lambda base_url: SlowServer())
    took = seconds_for_another_page_while_waiting(
        app_client, lambda: app_client.post("/api/ai-config/models?provider=ollama")
    )
    assert took < 0.8


def test_testing_the_connection_does_not_hold_up_other_requests(app_client, monkeypatch):
    from core import ai_provider

    def slow_check(self):
        time.sleep(1.5)
        raise RuntimeError("no answer")

    monkeypatch.setattr(ai_provider.AIProviderWrapper, "validate_connection", slow_check)
    body = {"chat": {"provider": "ollama", "model": "m"}}
    took = seconds_for_another_page_while_waiting(
        app_client, lambda: app_client.post("/api/ai-config/test", json=body)
    )
    assert took < 0.8
