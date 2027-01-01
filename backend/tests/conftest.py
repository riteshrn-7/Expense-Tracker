import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

CSV = (
    b"Date,Amount,Category,Description,Payment Method\n"
    b"2026-01-05,12.50,food,Lunch,card\n"
    b'2026-01-06,"1,200.00",Rent,January rent,bank\n'
    b"2026-01-07,45.25,Travel,Taxi,cash\n"
    b"2026-01-07,45.25,Travel,Taxi,cash\n"
    b"bad-date,5,Food,,\n"
)


@pytest.fixture
def settings():
    return Settings(max_upload_mb=1, max_rows=1000)


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def csv_bytes():
    return CSV


def upload(client, name="expenses.csv", content=CSV, **data):
    return client.post("/api/v1/datasets", files={"file": (name, content)}, data=data)


ANALYTICS_CSV = (
    b"date,amount,category,description,payment_method\n"
    b"2026-01-05,100,Food,Lunch,Card\n"
    b"2026-01-05,50,Food,Dinner,Cash\n"
    b"2026-01-20,1200,Rent,Jan rent,Bank\n"
    b"2026-02-03,300,Travel,Taxi,Card\n"
    b"2026-02-14,80,Food,Cafe,\n"
    b"2026-03-01,1200,Rent,Mar rent,Bank\n"
)


def cleaned_dataset(client, content=ANALYTICS_CSV, name="spend.csv") -> str:
    """Upload + clean a known data set and return its id."""
    r = upload(client, name, content, auto_clean="true")
    assert r.status_code == 201, r.text
    return r.json()["dataset_id"]
