"""Reading files. Only reads, never changes the original file."""

import json
from pathlib import Path

import pandas as pd

from budget_manager.rules import COLUMNS, DataError


def load_csv(path):
    """Read a transactions CSV as plain text, so nothing is converted before validation."""
    path = Path(path)
    if not path.is_file():
        raise DataError(f"file not found: {path}")
    try:
        # dtype=str and keep_default_na=False keep every value exactly as written.
        raw = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except pd.errors.EmptyDataError:
        raise DataError(f"{path} is empty (it has no header row)")
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DataError(f"could not read {path} as CSV: {exc}")

    missing = [name for name in COLUMNS if name not in raw.columns]
    if missing:
        found = ", ".join(raw.columns)
        raise DataError(f"missing column(s): {', '.join(missing)} (found: {found})")
    if raw.empty:
        raise DataError(f"{path} has a header but no transactions")
    return raw


def json_to_csv(json_path, csv_path):
    """Adapter for Practice 1: turn its transactions.json into a CSV this release can read."""
    json_path = Path(json_path)
    csv_path = Path(csv_path)
    if not json_path.is_file():
        raise DataError(f"file not found: {json_path}")
    if csv_path.exists():
        raise DataError(f"{csv_path} already exists, choose a new name")
    try:
        records = json.loads(json_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DataError(f"{json_path} is not valid JSON (line {exc.lineno})")
    if not isinstance(records, list):
        raise DataError(f"{json_path} should contain a list of transactions")
    frame = pd.DataFrame(records)
    frame.to_csv(csv_path, index=False)
    return len(frame)
