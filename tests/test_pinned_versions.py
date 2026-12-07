"""Audit items 3 and 10: every install gets the same library versions, and the
hand-started frontend listens on this computer only."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def requirement_lines():
    text = (REPO / "backend" / "requirements.txt").read_text(encoding="utf-8").replace("\\\n", " ")
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


def test_every_python_library_has_an_exact_version_and_a_checksum():
    lines = requirement_lines()
    assert len(lines) > 14, "the lock file should list the libraries' own dependencies too"
    loose = [line.split()[0] for line in lines if not re.match(r"^[A-Za-z0-9._\[\]-]+==\S+", line) or "--hash=sha256:" not in line]
    assert not loose, f"not pinned: {loose}"


def test_the_libraries_the_app_asks_for_are_all_in_the_lock_file():
    wanted = [
        re.split(r"[\[<>=! ]", line.strip())[0].lower().replace("_", "-").replace(".", "-")
        for line in (REPO / "backend" / "requirements.in").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    locked = {re.split(r"[\[=]", line)[0].lower().replace("_", "-").replace(".", "-") for line in requirement_lines()}
    assert wanted and not [w for w in wanted if w not in locked]


def test_backend_image_refuses_a_library_whose_checksum_does_not_match():
    assert "--require-hashes" in (REPO / "backend" / "Dockerfile").read_text(encoding="utf-8")


@pytest.mark.parametrize("compose_file", ["docker-compose.yml", "docker-compose.hub.yml"])
def test_ollama_image_is_pinned(compose_file):
    images = re.findall(r"^\s*image:\s*(ollama/ollama\S*)", (REPO / compose_file).read_text(encoding="utf-8"), re.MULTILINE)
    assert images and all(re.fullmatch(r"ollama/ollama:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}", i) for i in images), images


def frontend_host(env_extra):
    import os

    script = (
        "import('vite').then(v => v.resolveConfig({}, 'serve'))"
        ".then(c => console.log(JSON.stringify({host: c.server.host})))"
    )
    out = subprocess.run(
        ["node", "-e", script], cwd=REPO, env={**os.environ, **env_extra}, capture_output=True, text=True, timeout=120
    )
    assert out.returncode == 0, out.stderr[-500:]
    return json.loads(out.stdout.strip().splitlines()[-1])["host"]


needs_node = pytest.mark.skipif(
    shutil.which("node") is None or not (REPO / "node_modules").exists(), reason="frontend libraries not installed"
)


@needs_node
def test_hand_started_frontend_listens_on_this_computer_only():
    host = frontend_host({"MHT_FRONTEND_HOST": ""})
    assert host in ("127.0.0.1", "localhost"), f"ACCESS LEAK: npm run dev listens on {host}"


@needs_node
def test_frontend_inside_docker_can_still_be_reached_through_the_published_port():
    assert frontend_host({"MHT_FRONTEND_HOST": "0.0.0.0"}) == "0.0.0.0"
    assert "MHT_FRONTEND_HOST=0.0.0.0" in (REPO / "Dockerfile.frontend").read_text(encoding="utf-8")
