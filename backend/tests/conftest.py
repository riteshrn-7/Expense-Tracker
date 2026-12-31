import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

CSV = (
    "Date,Amount,Category,Description,Payment Method\n"
    "2026-01-05,12.50,food,Lunch,card\n"
    "2026-01-06,\"1,200.00\",Rent,January rent,bank\n"
    "2026-01-07,45.25,Travel,Taxi,cash\n"
    "2026-01-07,45.25,Travel,Taxi,cash\n"
    "bad-date,5,Food,,\n"
).encode()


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
    return client.post("/api/upload", files={"file": (name, content)}, data=data)
