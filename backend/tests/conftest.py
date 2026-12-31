from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path / "data", max_upload_mb=1, max_rows=1000)


@pytest.fixture
def client(settings) -> TestClient:
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


FIXTURE_DIR = Path(__file__).parent / "fixtures"
SAMPLES_DIR = Path(__file__).resolve().parents[2] / "docs" / "samples"


@pytest.fixture
def fixture_bytes():
    """Return the raw bytes of a file from tests/fixtures."""
    return lambda name: (FIXTURE_DIR / name).read_bytes()
