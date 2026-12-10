"""Writes the report CSVs. Never touches the original transaction file."""

from pathlib import Path

from budget_manager import analysis
from budget_manager.rules import DataError

MONTHLY_FILE = "monthly_summary.csv"
RANKING_FILE = "category_ranking.csv"


def export_reports(df, out_dir, source_file):
    """Write the monthly summary and the category ranking. Returns the two paths."""
    out_dir = Path(out_dir)
    targets = {MONTHLY_FILE: analysis.monthly_summary(df), RANKING_FILE: analysis.expense_ranking(df)}

    # Safety check first: no export may overwrite the input file.
    for name in targets:
        if (out_dir / name).resolve() == Path(source_file).resolve():
            raise DataError(f"refusing to overwrite the transaction file {source_file}")

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, table in targets.items():
        path = out_dir / name
        table.to_csv(path, index=False, float_format="%.2f")
        paths.append(path)
    return paths
