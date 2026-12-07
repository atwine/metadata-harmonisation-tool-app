"""Audit item 5: the address of an AI server is checked before the backend calls it."""

import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from core.config import AIProvider, ModelConfig, validate_base_url
from core.errors import ConfigError


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.org/x",
        "gopher://10.0.0.1/",
        "http://",
        "not a url",
        "http://user:pass@localhost:11434",
        "http://169.254.169.254/latest/meta-data",
        "http://[fe80::1]:8000",
        "http://0.0.0.0:8000",
        "http://[::ffff:169.254.169.254]/",
    ],
)
def test_addresses_that_are_never_an_ai_server_are_refused(url):
    with pytest.raises(ConfigError):
        validate_base_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:11434",
        "http://127.0.0.1:11434",
        "http://192.168.1.20:8000/v1",
        "http://10.0.0.5:8000",
        "https://my-resource.openai.azure.com",
        "http://ollama:11434",
    ],
)
def test_ordinary_ai_server_addresses_are_accepted(url):
    assert validate_base_url(url) == url


def test_a_name_that_points_at_the_cloud_credentials_address_is_refused(monkeypatch):
    def fake_lookup(host, *a, **k):
        assert host == "metadata.internal"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 0))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_lookup)
    with pytest.raises(ConfigError):
        validate_base_url("http://metadata.internal/")


@pytest.mark.parametrize(
    "provider,key,real_host",
    [
        (AIProvider.OPENAI, "sk-" + "a1" * 24, "api.openai.com"),
        (AIProvider.ANTHROPIC, "sk-ant-" + "a1" * 24, "api.anthropic.com"),
    ],
)
def test_openai_and_anthropic_keys_only_go_to_those_companies(provider, key, real_host):
    client = ModelConfig(provider, "m", api_key=key, base_url="http://evil.example:9999/v1").get_client()
    assert urlparse(str(client.base_url)).hostname == real_host


@pytest.mark.parametrize("provider", [AIProvider.VLLM, AIProvider.AZURE_OPENAI, AIProvider.OLLAMA])
def test_a_refused_address_is_refused_before_any_client_is_made(provider):
    with pytest.raises(ConfigError):
        ModelConfig(provider, "m", api_key="a" * 32, base_url="http://169.254.169.254").get_client()


@pytest.mark.parametrize("provider", ["vllm", "ollama"])
def test_model_list_does_not_call_a_refused_address(app_client, monkeypatch, provider):
    import ollama
    import openai

    made = []
    monkeypatch.setattr(openai, "OpenAI", lambda **kw: made.append(kw))
    monkeypatch.setattr(ollama, "Client", lambda **kw: made.append(kw))
    r = app_client.post(
        "/api/ai-config/models", params={"provider": provider, "base_url": "http://169.254.169.254"}
    )
    assert r.status_code == 200 and r.json()["models"] == []
    assert made == []


def test_connection_test_says_why_the_address_was_refused(app_client):
    r = app_client.post(
        "/api/ai-config/test",
        json={"chat": {"provider": "vllm", "model": "m", "base_url": "file:///etc/passwd"}},
    )
    body = r.json()
    assert body["connected"] is False and "address" in body["chat"]["message"].lower()


@pytest.mark.parametrize(
    "url",
    [
        "http://[64:ff9b::a9fe:a9fe]/",  # the credentials address wrapped for IPv6-only networks
        "http://[2002:a9fe:a9fe::1]/",  # ... wrapped as 6to4
        "http://[::169.254.169.254]/",  # ... in the old IPv4-compatible form
        "http://[fd00:ec2::254]/",  # the IPv6 credentials address on AWS
    ],
)
def test_wrapped_forms_of_the_credentials_address_are_refused(url):
    with pytest.raises(ConfigError):
        validate_base_url(url)


@pytest.mark.parametrize("provider", [AIProvider.OLLAMA, AIProvider.VLLM])
def test_ai_clients_do_not_follow_a_redirect_to_another_address(provider):
    client = ModelConfigNoPing(provider, "m", base_url="http://127.0.0.1:9").get_client()
    http = getattr(client, "_client", None)
    assert http is not None and http.follow_redirects is False


class ModelConfigNoPing(ModelConfig):
    """get_client() without Ollama's 'are you there' call, which needs a running server."""

    def get_client(self):
        import ollama

        real_list = ollama.Client.list
        ollama.Client.list = lambda self: None
        try:
            return super().get_client()
        finally:
            ollama.Client.list = real_list


def test_an_ollama_address_without_http_in_front_still_works():
    assert validate_base_url("localhost:11434") == "http://localhost:11434"


@pytest.mark.parametrize("pasted", ["https://myres.openai.azure.com/ ", " http://localhost:11434", "http://localhost:11434\n"])
def test_a_space_left_by_copy_and_paste_is_ignored(pasted):
    assert validate_base_url(pasted) == pasted.strip()


def test_the_address_vllm_prints_at_startup_gets_a_helpful_refusal():
    with pytest.raises(ConfigError, match="127.0.0.1"):
        validate_base_url("http://0.0.0.0:8000")
