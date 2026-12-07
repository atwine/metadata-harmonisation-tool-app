"""Ollama counts as ready only once both AI models are downloaded, so the app
does not open before Initialise can work."""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def healthcheck(compose_file: str) -> str:
    text = (REPO / compose_file).read_text(encoding="utf-8")
    ollama = text.split("  ollama:", 1)[1].split("\n  backend:", 1)[0]
    return ollama.split("healthcheck:", 1)[1].split("restart:", 1)[0]


@pytest.mark.parametrize("compose_file", ["docker-compose.yml", "docker-compose.hub.yml"])
def test_ready_means_both_models_are_listed(compose_file):
    check = healthcheck(compose_file)
    assert "OLLAMA_DEFAULT_CHAT_MODEL" in check and "OLLAMA_DEFAULT_EMBEDDING_MODEL" in check
    assert "grep" in check


@pytest.mark.parametrize("compose_file", ["docker-compose.yml", "docker-compose.hub.yml"])
def test_a_model_with_a_longer_name_does_not_count(compose_file):
    """nomic-embed-text-v2 is not nomic-embed-text: the whole name has to match, and both models."""
    check = healthcheck(compose_file)
    assert check.count("grep -qxF") == 2 and "&&" in check and "||" not in check


@pytest.mark.parametrize("compose_file", ["docker-compose.yml", "docker-compose.hub.yml"])
def test_a_slow_first_download_is_not_reported_as_a_failure(compose_file):
    check = healthcheck(compose_file)
    minutes = int(re.search(r"start_period:\s*(\d+)m", check).group(1))
    assert minutes >= 30
