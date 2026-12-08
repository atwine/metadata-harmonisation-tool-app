"""The app's own pages may save and read, under any of this computer's three names.

`npm run dev` prints http://127.0.0.1:8080, so a page opened there must be able to
save and read. Only the app's own ports count: a page served by some other web
server on this computer (another dev server, a downloaded HTML file opened through a
local server) is refused, like any other website. Look-alike addresses stay refused.
"""

import pytest

APP_PORTS = [8080, 5173, 4173, 8788]
LOCAL_PAGES = [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1", "[::1]") for port in APP_PORTS]
NOT_LOCAL = [
    "https://evil.example",
    "http://127.0.0.1.evil.example:8080",
    "http://localhost.evil.example:8080",
    "http://127.0.0.2:8080",
    "https://127.0.0.1:8080",
    "http://127.0.0.1:",
    "null",
    # Other web servers on this computer are not the app.
    "http://localhost",
    "http://127.0.0.1",
    "http://localhost:3000",
    "http://127.0.0.1:9999",
    "http://[::1]:8000",
    "http://localhost:80800",
]

@pytest.mark.parametrize("origin", LOCAL_PAGES)
def test_a_page_on_this_computer_can_save(app_client, origin):
    r = app_client.post("/api/initialise/clear-workspace", headers={"Origin": origin})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("origin", LOCAL_PAGES)
def test_a_page_on_this_computer_can_read(app_client, origin):
    r = app_client.get("/api/studies/", headers={"Origin": origin})
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == origin


@pytest.mark.parametrize("origin", NOT_LOCAL)
def test_other_pages_still_cannot_save_or_read(app_client, origin):
    write = app_client.post("/api/initialise/clear-workspace", headers={"Origin": origin})
    assert write.status_code == 403
    read = app_client.get("/api/studies/", headers={"Origin": origin})
    assert read.headers.get("access-control-allow-origin") is None
