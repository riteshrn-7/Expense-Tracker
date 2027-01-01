from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import AppError, DatasetNotFound, register_error_handlers


def build_client():
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internals")

    @app.get("/missing")
    def missing():
        raise DatasetNotFound("No such dataset.", {"dataset_id": "abc"})

    @app.get("/typed")
    def typed(n: int):
        return {"n": n}

    return TestClient(app, raise_server_exceptions=False)


def test_app_error_uses_uniform_body():
    r = build_client().get("/missing")
    assert r.status_code == 404
    assert r.json() == {
        "error": {
            "code": "DATASET_NOT_FOUND",
            "message": "No such dataset.",
            "details": {"dataset_id": "abc"},
        }
    }


def test_validation_error_lists_fields():
    r = build_client().get("/typed", params={"n": "x"})
    body = r.json()["error"]
    assert r.status_code == 422 and body["code"] == "VALIDATION_ERROR"
    assert body["details"]["problems"][0]["field"] == "n"


def test_unknown_route_and_method():
    c = build_client()
    assert c.get("/nope").json()["error"]["code"] == "NOT_FOUND"
    assert c.post("/typed").json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_unexpected_error_does_not_leak():
    r = build_client().get("/boom")
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret" not in r.text


def test_all_error_classes_have_unique_codes():
    codes = [c.code for c in AppError.__subclasses__()]
    assert len(codes) == len(set(codes)) and "BAD_REQUEST" not in codes
