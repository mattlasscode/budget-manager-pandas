# Budget Manager, Release 2 (pandas)

This extends my Practice 1 budget manager. It reads a transactions CSV with pandas, checks the data, and prints a few summaries (overview, monthly summary, expense ranking with percentages). It can filter by month and category and export the reports as CSV.

**Commit ID of the reviewed version:** `56fea590f26a71614ba2767e9d96978aeb18ae4c`

## Setup

You need Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Data format and rules

The CSV must have these six columns: `id, date, kind, category, amount, currency`. Extra columns (like the `note` column from Practice 1) are ignored. Spaces around a value are removed, nothing else is corrected.

| column | rule |
|---|---|
| id | looks like `T001` (T and at least 3 digits), unique |
| date | a real date written `YYYY-MM-DD` |
| kind | `income` or `expense` |
| category | food, rent, transport, utilities, health, entertainment, education, salary, other |
| amount | a finite number greater than 0, at most 2 decimals |
| currency | EUR, USD or GBP |

Invalid rows are reported with their line number and the reason. They are left out of the analysis, but the original file is never changed.

## Commands

Run everything from this folder.

```bash
# 1. Analyse a file (overview, monthly summary, expense ranking)
python -m budget_manager analyze data/sample_transactions.csv

# 2. Filter by year-month and/or category
python -m budget_manager filter data/sample_transactions.csv --month 2026-10 --category food
python -m budget_manager filter data/sample_transactions.csv --month 2026-11
python -m budget_manager filter data/sample_transactions.csv --category health

# 3. Export the reports (written to exports/, never over the input file)
python -m budget_manager export data/sample_transactions.csv --out-dir exports

# Check a file and list the invalid rows (exit code 1 if there are any)
python -m budget_manager check data/sample_invalid.csv

# Convert the Practice 1 JSON data into a CSV for this release
python -m budget_manager json-to-csv data/transactions.json data/practice1.csv
```

Exit codes: `0` ok, `1` a file or data problem (message on stderr), `2` wrong usage. I did not add an interactive menu, the commands above cover the brief.

## Example output

`check` on the invalid sample (16 rows, 13 problems):

```text
Read 16 rows: 3 valid, 13 invalid.
  Row 4 (T002): duplicate id 'T002' (already used on row 3)
  Row 5 (T003): date must be a real date as YYYY-MM-DD, got '2026-09-31'
  Row 6 (T004): amount must be > 0, got '-12.00'
  Row 7 (T005): amount must be > 0, got '0'
  Row 8 (T006): amount must be a number, got 'abc'
  Row 9 (T007): amount must have at most 2 decimals, got '12.345'
  Row 10 (T008): kind must be one of income, expense, got 'expens'
  Row 11 (T009): category must be one of food, rent, transport, utilities, health, entertainment, education, salary, other, got 'shopping'
  Row 12 (T010): currency must be one of EUR, USD, GBP, got 'JPY'
  Row 13 (T011): amount is missing
  Row 14 (T012): amount must be finite, got 'inf'
  Row 15 (T013): date is missing
  Row 16 (14): id must look like T001, got '14'
```

`filter` for October and food:

```text
Read 26 rows: 26 valid, 0 invalid.

Matching transactions
  id       date    kind category  amount currency
T011 2026-10-05 expense     food   67.25      EUR
T014 2026-10-18 expense     food   31.40      EUR

Totals of the selection (per currency)
currency  transactions  income  expenses  balance
     EUR             2    0.00     98.65   -98.65
```

`analyze` on the sample file gives this ranking (shortened to EUR). Each share is the category total divided by the total expenses of the same currency, here 3556.35 EUR:

```text
currency  rank  category  total_expenses  share_of_expenses_pct  currency_expense_total
     EUR     1      rent         2850.00                  80.14                 3556.35
     EUR     2      food          238.80                   6.71                 3556.35
     EUR     3 utilities          126.45                   3.56                 3556.35
```

The exported files from the sample are in `exports/`: `monthly_summary.csv` (currency, month, income, expenses, balance) and `category_ranking.csv` (currency, rank, category, total_expenses, share_of_expenses_pct, currency_expense_total).

## Tests

```bash
python -m pytest -v
```

16 tests, all passing. They cover the normal summary and ranking (expected numbers added by hand), filters, boundaries (0.01, 0, leap day, 3 decimals, 31 Oct vs 1 Nov), the invalid sample with exact messages, missing columns, missing file, empty file, the export read-back and the exit codes.

## How it works (in my words)

- **Monthly grouping:** after validation I add a `month` column (`YYYY-MM`) from the date. Then `pivot_table` with `index=["currency", "month"]` and `columns="kind"` sums the amounts, and balance is income minus expenses. Currency is part of the index, so EUR and USD never get added.
- **Category percentage:** I keep only expenses, `groupby(["currency", "category"])` sums them, and each total is divided by the sum of expenses of the same currency. If that sum is 0 the share is shown as `N/A`.
- **Invalid rows:** every column is read as text. Each rule makes a column of messages, and a row is invalid if any message is not empty. Duplicate ids are checked after that: the first row with the id is kept and later ones are rejected with the line of the first one.
- **One pandas operation I can explain:** `pd.to_numeric(amounts, errors="coerce")` turns `abc` into NaN instead of crashing, so I can report it as "amount must be a number".
- **One test and what I expected:** `test_ranking_order_and_percentages`. Rent is 3 x 950 = 2850 and EUR expenses are 3556.35, so I expected 2850 / 3556.35 = 80.14 % and the EUR shares to add up to about 100.

## Interpretation

Two findings from the sample (EUR):

1. Rent is 2850.00 of 3556.35 EUR spent, which is 80.14 % of all EUR expenses. Food is next with 238.80 (6.71 %).
2. Monthly expenses went from 1163.25 (September) to 1180.15 (October) and 1212.95 (November), about +4.3 % over two months. The balance stayed positive every month (1486.75, 1319.85, 1287.05), but it fell each month.

Limitation: the sample is only 26 made-up transactions over three months, and USD and GBP are not converted, so there is no single total across currencies. With so little data, the percentages say little about real habits.

## Known limitations

- Amounts are floats, rounded to 2 decimals in the reports. `Decimal` would be safer for money.
- Only EUR, USD and GBP are accepted, and there is no exchange rate conversion.
- The category list is fixed. A new category has to be added in `budget_manager/rules.py`.
- If an id is repeated, the first valid row is kept. If the later row was the correct one, the user has to fix the file.
- The CSV is read as UTF-8 with commas as separator.
