from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_frontend_is_served_at_the_root(client):
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "Expense Tracker" in r.text
    assert client.get("/app.js").status_code == 200
    assert client.get("/login.html").status_code == 200


def test_api_routes_win_and_unknown_api_paths_stay_json(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_static_files_cannot_escape_the_frontend_folder(client):
    for path in ("/../backend/app/main.py", "/..%2Fbackend%2Fapp%2Fmain.py", "/%2e%2e/README.md"):
        r = client.get(path)
        assert r.status_code == 404 or "create_app" not in r.text


def test_frontend_can_be_disabled():
    app = create_app(Settings(frontend_dir=None))
    c = TestClient(app, raise_server_exceptions=False)
    assert c.get("/").status_code == 404
    assert c.get("/api/v1/health").status_code == 200
