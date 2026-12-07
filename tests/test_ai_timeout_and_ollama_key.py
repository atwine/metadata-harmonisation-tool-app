"""The Timeout setting reaches the AI clients, and a key left in the computer's
environment is never attached to requests for an address the request names."""

import datetime
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from core.config import AIProvider, ModelConfig, ollama_client, openai_compat_client  # noqa: E402


def _no_ping(monkeypatch):
    import ollama

    monkeypatch.setattr(ollama.Client, "list", lambda self: None)


def _seconds(client) -> float:
    """The time limit the client will really use, whichever library built it."""
    timeout = client.timeout if hasattr(client, "timeout") else client._client.timeout
    return timeout if isinstance(timeout, (int, float)) else timeout.read


@pytest.mark.parametrize(
    "provider, extra",
    [
        (AIProvider.OLLAMA, {"base_url": "http://127.0.0.1:9"}),
        (AIProvider.VLLM, {"base_url": "http://127.0.0.1:9"}),
        (AIProvider.OPENAI, {"api_key": "sk-" + "a" * 40}),
        (AIProvider.ANTHROPIC, {"api_key": "sk-ant-" + "a" * 40}),
        (AIProvider.AZURE_OPENAI, {"api_key": "a" * 32, "base_url": "https://myres.openai.azure.com"}),
    ],
)
def test_the_timeout_setting_reaches_the_ai_client(monkeypatch, provider, extra):
    _no_ping(monkeypatch)
    client = ModelConfig(provider, "m", request_timeout=5, **extra).get_client()
    assert _seconds(client) == 5


@pytest.mark.parametrize("provider", [AIProvider.VLLM, AIProvider.OPENAI, AIProvider.ANTHROPIC])
def test_the_library_does_not_retry_on_top_of_the_apps_own_retries(provider):
    """Otherwise a 5 second Timeout becomes 15 seconds for each of the app's own attempts."""
    extra = {
        AIProvider.VLLM: {"base_url": "http://127.0.0.1:9"},
        AIProvider.OPENAI: {"api_key": "sk-" + "a" * 40},
        AIProvider.ANTHROPIC: {"api_key": "sk-ant-" + "a" * 40},
    }[provider]
    assert ModelConfig(provider, "m", request_timeout=5, **extra).get_client().max_retries == 0


def test_listing_models_has_a_time_limit_too():
    assert _seconds(ollama_client("http://127.0.0.1:9")) > 0
    assert _seconds(openai_compat_client("http://127.0.0.1:9", None)) > 0


def test_an_ollama_key_in_the_environment_is_not_sent_to_a_named_address(monkeypatch):
    monkeypatch.setenv("OLLAMA_API_KEY", "secret-from-the-environment")
    client = ollama_client("http://127.0.0.1:9")
    assert "authorization" not in client._client.headers


def test_audit_time_has_one_timezone_ending(app_client, initialised_study):
    body = {"codebook_var": "age", "marked": "Successfully mapped"}
    assert app_client.put("/api/mappings/ST/variable/age", json=body).status_code == 200
    stamp = app_client.get("/api/mappings/ST/audit").json()["records"][0]["timestamp"]
    assert not stamp.endswith("+00:00Z")
    assert datetime.datetime.fromisoformat(stamp).utcoffset() == datetime.timedelta(0)
