# Data Cleaning Rules

Cleaning runs when you call `POST /datasets/{id}/clean` (or upload with `auto_clean=true`).
Every decision is counted in the `CleaningReport`, and every dropped row is listed with its
original row number (header = row 1), a reason and the offending value (first 200 rows;
`dropped_rows_truncated` says when the list was cut).

## Before cleaning: validation (at upload)
1. Only `.csv`, `.xlsx`, `.xls` and `.json` are accepted, up to 10 MB and 100,000 rows.
2. Headers are matched to canonical columns by alias, ignoring case, spaces and punctuation
   (`Txn_Date`, `Amt`, `Paid By`, `Notes` ...). Unknown columns are ignored and reported as warnings.
3. `date`, `amount` and `category` columns must be present (`MISSING_REQUIRED_COLUMNS`).
   `description` and `payment_method` are optional.

## Cleaning steps (in order)
1. **Tidy text.** Trim, collapse repeated spaces, treat `n/a`, `null`, `none`, `-`, `?` and
   similar placeholders as empty.
2. **Standardise labels.** Categories and payment methods become Title Case so `food`,
   `FOOD ` and `Food` merge. Known acronyms stay upper case (`UPI`, `NEFT`, `ATM` ...).
3. **Parse dates** from mixed formats (`2026-01-05`, `5 Jan 2026`, `05/01/2026`, `20260105`,
   Excel serial numbers, timestamps with time zones). Year-first dates are never read
   day-first. `dayfirst=true` makes ambiguous `03/04/2026` mean 3 April.
4. **Parse amounts**: strip currency symbols and codes (`₹`, `$`, `Rs.`, `USD`), thousands
   separators in `1,234.56`, `1.234,56` and `1,00,000` styles, `(50.00)` as negative. Results
   are rounded to 2 decimal places.
5. **Drop unusable rows**, each counted under the first reason that applies:

   | reason | meaning |
   |---|---|
   | `missing_date` / `invalid_date` | blank or unreadable date |
   | `missing_amount` / `invalid_amount` | blank or unreadable amount |
   | `missing_category` | no category (unless `default_category` is given, which fills it instead) |
   | `non_positive_amount` | zero or negative; v1 tracks expenses only, so refunds are not netted off |

6. **Remove exact duplicates** (same date, amount, category, description and payment method
   after steps 1-4); the first occurrence stays. Disable with `drop_duplicates=false`.
7. **Sort** by date and report `rows_before`, `rows_after`, per-reason counts, `fixes`
   (text cells tidied, categories standardised, categories filled) and the date range.

If nothing usable remains the request fails with `EMPTY_AFTER_CLEANING`, the dataset stays
`uploaded`, and the error details include the per-reason counts.
