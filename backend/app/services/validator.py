"""Structural validation: can this table be treated as expense data at all?"""

from dataclasses import dataclass, field

import pandas as pd

from app.errors import EmptyFile, MissingColumns, TooManyRows
from app.services.parser import ParsedTable
from app.services.schema import CANONICAL, REQUIRED, map_columns

ROW_COLUMN = "_row"  # 1-based row number in the original file, header counted as row 1


@dataclass
class ValidatedTable:
    df: pd.DataFrame  # canonical columns (+ _row), all text
    column_mapping: dict[str, str]
    warnings: list[str] = field(default_factory=list)


def validate_table(table: ParsedTable, max_rows: int) -> ValidatedTable:
    df = table.df
    if len(df) == 0:
        raise EmptyFile("The file has a header but no data rows.")
    if len(df) > max_rows:
        raise TooManyRows(
            f"The file has {len(df):,} rows; the limit is {max_rows:,}.",
            {"rows": len(df), "max_rows": max_rows},
        )

    mapping, ignored = map_columns(list(df.columns))
    found = set(mapping.values())
    missing = [c for c in REQUIRED if c not in found]
    if missing:
        raise MissingColumns(
            "Could not find the required column(s): " + ", ".join(missing) + ".",
            {"missing": missing, "found_headers": [str(c) for c in df.columns]},
        )

    out = df[list(mapping)].rename(columns=mapping).copy()
    for col in CANONICAL:
        if col not in out.columns:
            out[col] = ""
    out[ROW_COLUMN] = range(2, len(out) + 2)
    out = out[[*CANONICAL, ROW_COLUMN]].reset_index(drop=True)

    warnings = list(table.warnings)
    if ignored:
        warnings.append("Ignored column(s): " + ", ".join(ignored) + ".")
    if "category" not in found:
        warnings.append("No category column found; rows will be grouped as 'Uncategorized'.")
    return ValidatedTable(df=out, column_mapping=mapping, warnings=warnings)
