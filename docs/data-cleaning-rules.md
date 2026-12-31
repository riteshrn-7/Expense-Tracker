# Data Cleaning Rules

Applied in order. Every step is counted in the `CleaningReport`.

1. Normalise headers and map known aliases to canonical column names.
2. Trim whitespace; standardise category casing.
3. Parse dates from mixed formats; unparseable values become invalid records.
4. Parse amounts (strip currency symbols and thousands separators, handle parentheses);
   non-numeric values become invalid records.
5. Drop rows missing a required field (`date`, `amount`, `category`).
6. Remove exact duplicate rows (first occurrence kept).
7. Reject invalid records (zero or negative amounts in v1).
8. Report rows in, rows out, per-rule counts and sample rejected rows with reasons.
