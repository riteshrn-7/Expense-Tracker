import pandas as pd
import pytest

from app.core.exceptions import DatasetNotCleanedError, DatasetNotFoundError
from app.repositories.file_repository import FileDatasetRepository
from app.schemas.dataset import DatasetStatus, FileFormat


@pytest.fixture
def repo(tmp_path):
    return FileDatasetRepository(tmp_path)


@pytest.fixture
def raw():
    return pd.DataFrame({"Date": ["2024-01-05", "2024-01-06"], "Amt": ["10", "20.5"]})


def test_create_then_get_roundtrip(repo, raw):
    created = repo.create("exp.csv", FileFormat.CSV, raw)
    fetched = repo.get(created.dataset_id)
    assert fetched == created
    assert fetched.status == DatasetStatus.UPLOADED
    assert fetched.row_count == 2
    assert fetched.columns == ["Date", "Amt"]


def test_raw_frame_roundtrips(repo, raw):
    meta = repo.create("exp.csv", FileFormat.CSV, raw)
    pd.testing.assert_frame_equal(repo.load_raw(meta.dataset_id), raw)


def test_cleaned_requires_cleaning_first(repo, raw):
    meta = repo.create("exp.csv", FileFormat.CSV, raw)
    with pytest.raises(DatasetNotCleanedError):
        repo.load_cleaned(meta.dataset_id)
    with pytest.raises(DatasetNotCleanedError):
        repo.load_cleaning_report(meta.dataset_id)


def test_save_cleaned_updates_status_and_stores_report(repo, raw):
    meta = repo.create("exp.csv", FileFormat.CSV, raw)
    cleaned = pd.DataFrame({"date": ["2024-01-05"], "amount": [10.0], "category": ["Food"]})
    updated = repo.save_cleaned(meta.dataset_id, cleaned, {"rows_in": 2, "rows_out": 1})
    assert updated.status == DatasetStatus.CLEANED
    assert updated.cleaned_row_count == 1
    assert updated.updated_at >= meta.updated_at
    assert repo.get(meta.dataset_id).status == DatasetStatus.CLEANED
    assert repo.load_cleaning_report(meta.dataset_id) == {"rows_in": 2, "rows_out": 1}
    pd.testing.assert_frame_equal(repo.load_cleaned(meta.dataset_id), cleaned)


def test_delete_removes_dataset(repo, raw):
    meta = repo.create("exp.csv", FileFormat.CSV, raw)
    repo.delete(meta.dataset_id)
    with pytest.raises(DatasetNotFoundError):
        repo.get(meta.dataset_id)


@pytest.mark.parametrize("bad_id", ["missing", "../../etc/passwd", "0" * 32, ""])
def test_unknown_or_malicious_ids_are_not_found(repo, bad_id):
    with pytest.raises(DatasetNotFoundError):
        repo.get(bad_id)
