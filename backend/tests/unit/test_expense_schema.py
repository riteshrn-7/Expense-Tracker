from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.expense import CANONICAL_COLUMNS, REQUIRED_COLUMNS, ExpenseRecord


def test_valid_record_defaults_optional_fields():
    rec = ExpenseRecord(date=date(2024, 1, 5), amount=120.5, category="Food")
    assert rec.description == ""
    assert rec.payment_method == ""


@pytest.mark.parametrize("amount", [0, -5])
def test_amount_must_be_positive(amount):
    with pytest.raises(ValidationError):
        ExpenseRecord(date=date(2024, 1, 5), amount=amount, category="Food")


def test_category_cannot_be_empty():
    with pytest.raises(ValidationError):
        ExpenseRecord(date=date(2024, 1, 5), amount=1, category="")


def test_required_columns_are_part_of_canonical_set():
    assert set(REQUIRED_COLUMNS) <= set(CANONICAL_COLUMNS)
