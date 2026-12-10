"""The pandas analysis. Works on the valid transactions only.

Every total is calculated per currency, so EUR, USD and GBP are never added together.
"""

import re

import pandas as pd

from budget_manager.rules import CATEGORIES, DataError, KINDS


def income_and_expenses(df, by):
    """Income, expenses and balance for each group in `by` (a list of column names)."""
    table = df.pivot_table(index=by, columns="kind", values="amount", aggfunc="sum", fill_value=0)
    table = table.reindex(columns=KINDS, fill_value=0).astype(float)  # always has both columns
    table = table.rename(columns={"expense": "expenses"})
    table["balance"] = table["income"] - table["expenses"]
    return table


def overview(df):
    """Number of transactions, income, expenses and balance for each currency."""
    table = income_and_expenses(df, ["currency"])
    table.insert(0, "transactions", df.groupby("currency").size())
    return table.round(2).reset_index()


def monthly_summary(df):
    """Income, expenses and balance for each currency and year-month."""
    table = income_and_expenses(df, ["currency", "month"])
    return table.round(2).reset_index().sort_values(["currency", "month"], ignore_index=True)


def share_of(part, total):
    """Percentage of the total, or N/A when the total is zero."""
    if total == 0:
        return "N/A"
    return round(100 * part / total, 2)


def expense_ranking(df):
    """Spending by category, highest first, with each category's share of expenses.

    The denominator of the percentage is the total expenses of the same currency
    (inside whatever data was passed in).
    """
    expenses = df[df["kind"] == "expense"]
    totals = expenses.groupby(["currency", "category"], as_index=False)["amount"].sum()
    totals = totals.rename(columns={"amount": "total_expenses"})

    # A currency with no expenses still gets one row, so the N/A case is visible.
    for currency in sorted(set(df["currency"]) - set(totals["currency"])):
        empty_row = pd.DataFrame([{"currency": currency, "category": "(none)", "total_expenses": 0.0}])
        totals = pd.concat([totals, empty_row], ignore_index=True)

    totals = totals.sort_values(["currency", "total_expenses", "category"], ascending=[True, False, True], ignore_index=True)
    totals["rank"] = totals.groupby("currency").cumcount() + 1
    totals["currency_expense_total"] = totals.groupby("currency")["total_expenses"].transform("sum")
    totals["share_of_expenses_pct"] = [
        share_of(part, whole) for part, whole in zip(totals["total_expenses"], totals["currency_expense_total"])
    ]
    totals[["total_expenses", "currency_expense_total"]] = totals[["total_expenses", "currency_expense_total"]].round(2)
    return totals[["currency", "rank", "category", "total_expenses", "share_of_expenses_pct", "currency_expense_total"]]


def filter_transactions(df, month=None, category=None):
    """Select a year-month (YYYY-MM) and/or a category. Both are optional."""
    if month is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise DataError(f"month must be YYYY-MM, got '{month}'")
    if category is not None and category not in CATEGORIES:
        raise DataError(f"unknown category '{category}' (allowed: {', '.join(CATEGORIES)})")
    mask = pd.Series(True, index=df.index)
    if month is not None:
        mask &= df["month"] == month
    if category is not None:
        mask &= df["category"] == category
    return df[mask].sort_values(["date", "id"], ignore_index=True)
