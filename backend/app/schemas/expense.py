"""Canonical expense record: the single shape every uploaded file is normalised to."""

from datetime import date

from pydantic import BaseModel, Field

REQUIRED_COLUMNS: tuple[str, ...] = ("date", "amount", "category")
OPTIONAL_COLUMNS: tuple[str, ...] = ("description", "payment_method")
CANONICAL_COLUMNS: tuple[str, ...] = REQUIRED_COLUMNS + OPTIONAL_COLUMNS


class ExpenseRecord(BaseModel):
    date: date
    amount: float = Field(gt=0, description="Positive amount in the dataset currency.")
    category: str = Field(min_length=1)
    description: str = ""
    payment_method: str = ""
