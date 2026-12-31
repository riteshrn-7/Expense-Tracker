import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.exceptions import DatasetNotFoundError, FileTooLargeError
from app.main import create_app


class Payload(BaseModel):
    amount: float


@pytest.fixture
def error_client() -> TestClient:
    app = create_app()

    @app.get("/boom/app-error")
    def app_error():
        raise DatasetNotFoundError("Dataset 'x' was not found.", {"dataset_id": "x"})

    @app.get("/boom/too-large")
    def too_large():
        raise FileTooLargeError("Too big.")

    @app.get("/boom/crash")
    def crash():
        raise RuntimeError("secret internal detail")

    @app.post("/boom/validate")
    def validate(payload: Payload):
        return payload

    return TestClient(app, raise_server_exceptions=False)


def test_app_error_uses_envelope(error_client):
    r = error_client.get("/boom/app-error")
    assert r.status_code == 404
    assert r.json() == {
        "error": {
            "code": "DATASET_NOT_FOUND",
            "message": "Dataset 'x' was not found.",
            "details": {"dataset_id": "x"},
        }
    }


def test_status_code_comes_from_error_class(error_client):
    assert error_client.get("/boom/too-large").status_code == 413


def test_validation_error_lists_issues(error_client):
    r = error_client.post("/boom/validate", json={"amount": "abc"})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"]["issues"][0]["field"] == "amount"


def test_unknown_route_is_enveloped(error_client):
    r = error_client.get("/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_unhandled_error_hides_internals(error_client):
    r = error_client.get("/boom/crash")
    assert r.status_code == 500
    body = r.json()["error"]
    assert body["code"] == "INTERNAL_ERROR"
    assert "secret" not in r.text
