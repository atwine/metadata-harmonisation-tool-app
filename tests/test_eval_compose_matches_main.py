"""Testing build only: its compose file must start Ollama the same way main's does.

docker-compose.eval.yml exists only on the testing branch, so a merge from main never
updates it. These tests fail when main's Ollama version or ready check changes and the
testing file is left behind.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def ollama_service(compose_file: str) -> str:
    """The text of the ollama service, from its name to the next service."""
    text = (REPO / compose_file).read_text(encoding="utf-8").replace("\r\n", "\n")
    return re.search(r"^  ollama:\n(.*?)(?=^  \w[\w-]*:\n)", text, re.MULTILINE | re.DOTALL).group(1)


def image(service: str) -> str:
    return re.search(r"^\s*image:\s*(\S+)", service, re.MULTILINE).group(1)


def healthcheck(service: str) -> str:
    return re.search(r"^    healthcheck:\n((?:      .*\n)+)", service, re.MULTILINE).group(1)


def test_ollama_image_is_the_one_main_pins():
    eval_image = image(ollama_service("docker-compose.eval.yml"))
    assert "@sha256:" in eval_image
    assert eval_image == image(ollama_service("docker-compose.hub.yml"))


def test_ready_check_is_the_one_main_uses():
    assert healthcheck(ollama_service("docker-compose.eval.yml")) == healthcheck(
        ollama_service("docker-compose.hub.yml")
    )
