"""Host-header check (finding F3): only the tool's own host names are answered."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import main  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    async def no_refresh():
        return None

    monkeypatch.setattr(main, "refresh_ontology", no_refresh)
    with TestClient(main.app, base_url="http://localhost:8000") as c:
        yield c


@pytest.mark.parametrize("host", ["localhost:8000", "LOCALHOST:8000", "127.0.0.1:8000", "[::1]:8000", "[::1]", "localhost"])
def test_own_hosts_are_answered(client, host):
    assert client.get("/api/studies/", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("host", ["evil.example:8000", "localhost.evil.example", "127.0.0.1.evil.example:8000", "[::2]:8000", ""])
def test_foreign_hosts_are_refused(client, host):
    r = client.get("/api/studies/", headers={"Host": host})
    assert r.status_code == 403


def test_no_setting_adds_host_names():
    """The old MHT_ALLOWED_HOSTS setting is gone: it opened the API to a
    network without giving other devices a working tool."""
    script = (
        "import sys; sys.path.insert(0, 'backend'); import main; "
        "from fastapi.testclient import TestClient; "
        "c = TestClient(main.app, base_url='http://localhost:8000'); "
        "print(c.get('/openapi.json', headers={'Host': 'lab-pc.local:8000'}).status_code)"
    )
    out = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parent.parent,
        env={**os.environ, "MHT_ALLOWED_HOSTS": "lab-pc.local"},
        capture_output=True, text=True, check=True,
    ).stdout
    assert out.strip() == "403"
