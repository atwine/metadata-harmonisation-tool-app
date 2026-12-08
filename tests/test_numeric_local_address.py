"""The app opened at 127.0.0.1 or [::1] is the same computer as localhost.

`npm run dev` prints http://127.0.0.1:8080, so a page opened there must be
able to save and read. Other sites, and look-alike addresses, stay refused.
"""

import pytest

LOCAL_PAGES = [
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "http://[::1]:8080",
    "http://127.0.0.1:5173",
    # Browsers leave port 80 out of the Origin header.
    "http://localhost",
    "http://127.0.0.1",
]
NOT_LOCAL = [
    "https://evil.example",
    "http://127.0.0.1.evil.example:8080",
    "http://localhost.evil.example:8080",
    "http://127.0.0.2:8080",
    "https://127.0.0.1:8080",
    "http://127.0.0.1:",
    "null",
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
