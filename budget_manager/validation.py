"""Checks every row and splits the data into valid and invalid rows.

Nothing is corrected quietly. The only cleaning is removing spaces around a value.
"""

import numpy as np
import pandas as pd

from budget_manager.rules import CATEGORIES, COLUMNS, CURRENCIES, ID_PATTERN, KINDS


def first_problem(checks, index):
    """checks is a list of (bad_mask, message). The first check that fails wins."""
    result = pd.Series("", index=index, dtype=object)
    for bad, message in reversed(checks):
        result = result.mask(bad, message)
    return result


def check_id(ids):
    return first_problem(
        [
            (ids == "", "id is missing"),
            (~ids.str.fullmatch(ID_PATTERN), "id must look like T001, got '" + ids + "'"),
        ],
        ids.index,
    )


def check_date(dates):
    """Returns the problems and the parsed dates (NaT where the date is bad)."""
    shape_ok = dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}")
    parsed = pd.to_datetime(dates, format="%Y-%m-%d", errors="coerce")
    problems = first_problem(
        [
            (dates == "", "date is missing"),
            (~shape_ok | parsed.isna(), "date must be a real date as YYYY-MM-DD, got '" + dates + "'"),
        ],
        dates.index,
    )
    return problems, parsed


def check_in_list(values, name, allowed):
    allowed_text = ", ".join(allowed)
    return first_problem(
        [
            (values == "", f"{name} is missing"),
            (~values.isin(allowed), f"{name} must be one of {allowed_text}, got '" + values + "'"),
        ],
        values.index,
    )


def check_amount(amounts):
    """Returns the problems and the amounts as numbers (NaN where bad)."""
    numbers = pd.to_numeric(amounts, errors="coerce")
    too_many_decimals = amounts.str.contains(r"\.\d{3,}")
    problems = first_problem(
        [
            (amounts == "", "amount is missing"),
            (numbers.isna(), "amount must be a number, got '" + amounts + "'"),
            (~np.isfinite(numbers), "amount must be finite, got '" + amounts + "'"),
            (numbers <= 0, "amount must be > 0, got '" + amounts + "'"),
            (too_many_decimals, "amount must have at most 2 decimals, got '" + amounts + "'"),
        ],
        amounts.index,
    )
    return problems, numbers


def validate(raw):
    """Split raw (all text) into (valid, invalid).

    valid has typed columns plus a month column. invalid has the line number
    in the file, the reason and the original values.
    """
    data = raw[COLUMNS].copy()
    for name in COLUMNS:
        data[name] = data[name].fillna("").astype(str).str.strip()
    data["row"] = data.index + 2  # line number in the file, the header is line 1

    date_problems, dates = check_date(data["date"])
    amount_problems, amounts = check_amount(data["amount"])
    problems = pd.DataFrame(
        {
            "id": check_id(data["id"]),
            "date": date_problems,
            "kind": check_in_list(data["kind"], "kind", KINDS),
            "category": check_in_list(data["category"], "category", CATEGORIES),
            "amount": amount_problems,
            "currency": check_in_list(data["currency"], "currency", CURRENCIES),
        }
    )

    # Duplicate ids: among the rows with no other problem, the first one is kept
    # and later ones are rejected. The original file is not touched.
    clean = (problems == "").all(axis=1)
    clean_ids = data["id"].where(clean)
    repeated = clean_ids.duplicated() & clean
    first_row = data[clean].drop_duplicates("id").set_index("id")["row"]
    later = data[repeated]
    problems.loc[repeated, "id"] = (
        "duplicate id '" + later["id"] + "' (already used on row " + later["id"].map(first_row).astype(str) + ")"
    )

    # Join the reasons, so a row with two faults shows both.
    reason = problems.apply(lambda row: "; ".join(text for text in row if text), axis=1)
    bad = reason != ""

    invalid = data.loc[bad, ["row", "id", "date", "kind", "category", "amount", "currency"]].copy()
    invalid.insert(2, "reason", reason[bad])

    valid = data.loc[~bad, COLUMNS].copy()
    valid["date"] = dates[~bad]
    valid["amount"] = amounts[~bad]
    valid["month"] = valid["date"].dt.strftime("%Y-%m")
    return valid.reset_index(drop=True), invalid.reset_index(drop=True)
