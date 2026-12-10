"""Tests for the pandas release. Run with: python -m pytest -v

The expected numbers were added up by hand from data/sample_transactions.csv.
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from budget_manager import analysis, cli, exports, loader, validation
from budget_manager.rules import DataError

DATA = Path(__file__).resolve().parents[1] / "data"
SAMPLE = DATA / "sample_transactions.csv"
INVALID = DATA / "sample_invalid.csv"


def load_valid(path=SAMPLE):
    valid, invalid = validation.validate(loader.load_csv(path))
    return valid, invalid


def make_file(tmp_path, lines, name="t.csv"):
    """Write a small CSV with the standard header and the given rows."""
    path = tmp_path / name
    path.write_text("id,date,kind,category,amount,currency\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return path


# 1. Normal case: the summaries on the sample file

def test_overview_and_monthly_summary_on_sample():
    valid, invalid = load_valid()
    assert len(valid) == 26 and len(invalid) == 0

    overview = analysis.overview(valid).set_index("currency")
    # EUR income: 2500 * 3 + 150 = 7650. EUR expenses: 1163.25 + 1180.15 + 1212.95 = 3556.35.
    assert overview.loc["EUR", "transactions"] == 21
    assert overview.loc["EUR", "income"] == 7650.00
    assert overview.loc["EUR", "expenses"] == 3556.35
    assert overview.loc["EUR", "balance"] == 4093.65
    # USD is kept apart: 300 income, 45 + 80 + 28.50 = 153.50 expenses.
    assert overview.loc["USD", "expenses"] == 153.50
    assert overview.loc["USD", "balance"] == 146.50

    monthly = analysis.monthly_summary(valid).set_index(["currency", "month"])
    assert monthly.loc[("EUR", "2026-09"), "income"] == 2650.00
    assert monthly.loc[("EUR", "2026-09"), "expenses"] == 1163.25
    assert monthly.loc[("EUR", "2026-10"), "balance"] == 1319.85
    # A month with only expenses has income 0 and a negative balance.
    assert monthly.loc[("USD", "2026-11"), "income"] == 0
    assert monthly.loc[("USD", "2026-11"), "balance"] == -108.50


def test_ranking_order_and_percentages():
    valid, _ = load_valid()
    ranking = analysis.expense_ranking(valid)
    eur = ranking[ranking["currency"] == "EUR"]
    assert eur["category"].tolist() == [
        "rent", "food", "utilities", "education", "transport", "entertainment", "health",
    ]
    # rent share = 2850 / 3556.35 = 80.14 %. The denominator is the EUR expense total.
    assert eur.iloc[0]["share_of_expenses_pct"] == 80.14
    assert (eur["currency_expense_total"] == 3556.35).all()
    assert eur["share_of_expenses_pct"].sum() == pytest.approx(100, abs=0.05)
    # USD and GBP get their own shares, not mixed with EUR.
    usd = ranking[ranking["currency"] == "USD"]
    assert usd["share_of_expenses_pct"].tolist() == [52.12, 29.32, 18.57]
    assert ranking[ranking["currency"] == "GBP"]["share_of_expenses_pct"].tolist() == [100.0]


# 2. Filter

def test_filter_by_month_and_category():
    valid, _ = load_valid()
    both = analysis.filter_transactions(valid, month="2026-10", category="food")
    assert both["id"].tolist() == ["T011", "T014"]
    assert both["amount"].sum() == pytest.approx(98.65)

    only_month = analysis.filter_transactions(valid, month="2026-11")
    assert len(only_month) == 9  # T016 to T021 (6) plus T024, T025 and T026 (3)

    only_category = analysis.filter_transactions(valid, category="health")
    assert only_category["id"].tolist() == ["T012"]

    nothing = analysis.filter_transactions(valid, month="2025-01")
    assert nothing.empty


def test_filter_rejects_bad_month_and_category():
    valid, _ = load_valid()
    with pytest.raises(DataError, match="month must be YYYY-MM"):
        analysis.filter_transactions(valid, month="2026-13")
    with pytest.raises(DataError, match="unknown category 'shopping'"):
        analysis.filter_transactions(valid, category="shopping")


# 3. Boundary cases

def test_month_boundaries_split_correctly():
    # 31 Oct and 1 Nov are one day apart but belong to different months.
    valid, _ = load_valid()
    monthly = analysis.monthly_summary(valid).set_index(["currency", "month"])
    assert monthly.loc[("EUR", "2026-10"), "expenses"] == 1180.15  # includes T015 on 2026-10-31 (48.00)
    assert monthly.loc[("EUR", "2026-11"), "income"] == 2500.00  # T016 on 2026-11-01


def test_amount_and_date_boundaries(tmp_path):
    path = make_file(
        tmp_path,
        [
            "T001,2026-09-01,expense,food,0.01,EUR",  # smallest allowed amount
            "T002,2026-09-01,expense,food,0.00,EUR",  # zero is not allowed
            "T003,2028-02-29,expense,food,5.00,EUR",  # leap day, real date
            "T004,2026-02-29,expense,food,5.00,EUR",  # not a leap year
            "T005,2026-09-01,expense,food,5.001,EUR",  # three decimals
        ],
    )
    valid, invalid = load_valid(path)
    assert valid["id"].tolist() == ["T001", "T003"]
    assert invalid["id"].tolist() == ["T002", "T004", "T005"]


def test_share_is_na_when_total_is_zero():
    assert analysis.share_of(0, 0) == "N/A"
    assert analysis.share_of(25, 200) == 12.5
    # A currency with income but no expenses shows N/A instead of dividing by zero.
    valid, _ = validation.validate(
        pd.DataFrame([{"id": "T001", "date": "2026-09-01", "kind": "income", "category": "salary", "amount": "100", "currency": "EUR"}])
    )
    ranking = analysis.expense_ranking(valid)
    assert ranking["category"].tolist() == ["(none)"]
    assert ranking["share_of_expenses_pct"].tolist() == ["N/A"]


# 4. Invalid data and file problems

def test_invalid_sample_gives_expected_reasons():
    valid, invalid = load_valid(INVALID)
    assert valid["id"].tolist() == ["T001", "T002", "T015"]
    reasons = dict(zip(invalid["row"], invalid["reason"]))
    assert len(invalid) == 13
    assert reasons[4] == "duplicate id 'T002' (already used on row 3)"
    assert reasons[5] == "date must be a real date as YYYY-MM-DD, got '2026-09-31'"
    assert reasons[6] == "amount must be > 0, got '-12.00'"
    assert reasons[8] == "amount must be a number, got 'abc'"
    assert reasons[9] == "amount must have at most 2 decimals, got '12.345'"
    assert reasons[13] == "amount is missing"
    assert reasons[14] == "amount must be finite, got 'inf'"
    assert reasons[16] == "id must look like T001, got '14'"


def test_duplicate_keeps_first_and_invalid_first_does_not_block(tmp_path):
    path = make_file(
        tmp_path,
        [
            "T001,2026-09-01,expense,food,-5,EUR",  # bad amount, so it does not claim the id
            "T001,2026-09-02,expense,food,5,EUR",  # this one is kept
            "T001,2026-09-03,expense,food,6,EUR",  # duplicate of row 3
        ],
    )
    valid, invalid = load_valid(path)
    assert valid["date"].dt.strftime("%Y-%m-%d").tolist() == ["2026-09-02"]
    assert invalid["row"].tolist() == [2, 4]
    assert "already used on row 3" in invalid.iloc[1]["reason"]


def test_one_row_can_have_two_problems(tmp_path):
    path = make_file(tmp_path, ["T001,2026-09-01,expens,food,abc,EUR"])
    _, invalid = load_valid(path)
    assert "kind must be one of" in invalid.iloc[0]["reason"]
    assert "amount must be a number" in invalid.iloc[0]["reason"]


def test_missing_columns_missing_file_and_empty_data(tmp_path):
    no_columns = tmp_path / "a.csv"
    no_columns.write_text("id,date,kind,amount\nT001,2026-09-01,expense,5\n")
    with pytest.raises(DataError, match="missing column.*category, currency"):
        loader.load_csv(no_columns)

    with pytest.raises(DataError, match="file not found"):
        loader.load_csv(tmp_path / "nope.csv")

    empty = tmp_path / "empty.csv"
    empty.write_text("")
    with pytest.raises(DataError, match="is empty"):
        loader.load_csv(empty)

    header_only = make_file(tmp_path, [], name="header.csv")
    with pytest.raises(DataError, match="no transactions"):
        loader.load_csv(header_only)


def test_original_file_is_not_changed_by_validation():
    before = INVALID.read_bytes()
    load_valid(INVALID)
    assert INVALID.read_bytes() == before


# 5. Export and read-back

def test_export_and_read_back(tmp_path):
    valid, _ = load_valid()
    monthly_path, ranking_path = exports.export_reports(valid, tmp_path / "out", SAMPLE)

    monthly = pd.read_csv(monthly_path)
    assert monthly.columns.tolist() == ["currency", "month", "income", "expenses", "balance"]
    assert len(monthly) == 6
    row = monthly[(monthly["currency"] == "EUR") & (monthly["month"] == "2026-09")].iloc[0]
    assert (row["income"], row["expenses"], row["balance"]) == (2650.00, 1163.25, 1486.75)

    ranking = pd.read_csv(ranking_path)
    assert ranking.columns.tolist() == [
        "currency", "rank", "category", "total_expenses", "share_of_expenses_pct", "currency_expense_total",
    ]
    assert ranking.iloc[0]["category"] == "rent"
    assert ranking.iloc[0]["total_expenses"] == 2850.00


def test_export_never_overwrites_the_input(tmp_path):
    valid, _ = load_valid()
    # Pretend the input file is called like one of the reports.
    clash = tmp_path / "monthly_summary.csv"
    clash.write_text(SAMPLE.read_text())
    before = clash.read_text()
    with pytest.raises(DataError, match="refusing to overwrite"):
        exports.export_reports(valid, tmp_path, clash)
    assert clash.read_text() == before


# 6. Command line and the Practice 1 adapter

def test_cli_exit_codes_and_messages(capsys, tmp_path):
    assert cli.main(["analyze", str(SAMPLE)]) == 0
    assert "Overview (per currency)" in capsys.readouterr().out

    assert cli.main(["check", str(INVALID)]) == 1
    assert "Read 16 rows: 3 valid, 13 invalid." in capsys.readouterr().out

    assert cli.main(["analyze", str(tmp_path / "nope.csv")]) == 1
    assert "error: file not found" in capsys.readouterr().err

    with pytest.raises(SystemExit) as stop:
        cli.main(["filter"])  # missing argument
    assert stop.value.code == 2


def test_json_adapter_round_trip(tmp_path):
    old = tmp_path / "transactions.json"
    old.write_text(json.dumps([
        {"id": "T001", "date": "2026-09-01", "kind": "income", "category": "salary", "amount": 2500.0, "currency": "EUR", "note": "x"},
        {"id": "T002", "date": "2026-09-02", "kind": "expense", "category": "rent", "amount": 950.0, "currency": "EUR", "note": ""},
    ]))
    new = tmp_path / "converted.csv"
    assert loader.json_to_csv(old, new) == 2
    valid, invalid = load_valid(new)  # the extra note column is ignored
    assert len(valid) == 2 and invalid.empty
    with pytest.raises(DataError, match="already exists"):
        loader.json_to_csv(old, new)
