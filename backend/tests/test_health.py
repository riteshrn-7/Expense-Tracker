from app.config import APP_VERSION, Settings


def test_health_ok(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "version": APP_VERSION}


def test_settings_defaults_and_env_override(monkeypatch):
    s = Settings()
    assert s.max_upload_bytes == 10 * 1024 * 1024
    monkeypatch.setenv("EXPENSE_MAX_UPLOAD_MB", "2")
    assert Settings().max_upload_bytes == 2 * 1024 * 1024
