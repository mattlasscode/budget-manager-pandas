"""Command line. Parses arguments, calls the other modules and prints the results.

Exit codes: 0 = ok, 1 = file or data problem (message on stderr), 2 = wrong usage.
"""

import argparse
import sys

from budget_manager import analysis, exports, loader, validation
from budget_manager.rules import CATEGORIES, DataError


def build_parser():
    parser = argparse.ArgumentParser(prog="budget_manager", description="Budget analysis with pandas")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="validate a CSV and list the invalid rows")
    check.add_argument("csv_file")

    analyze = commands.add_parser("analyze", help="overview, monthly summary and expense ranking")
    analyze.add_argument("csv_file")

    flt = commands.add_parser("filter", help="show transactions for a month and/or category")
    flt.add_argument("csv_file")
    flt.add_argument("--month", help="year-month, e.g. 2026-10")
    flt.add_argument("--category", help=", ".join(CATEGORIES))

    export = commands.add_parser("export", help="write the monthly summary and category ranking as CSV")
    export.add_argument("csv_file")
    export.add_argument("--out-dir", default="exports", help="folder for the reports (default: exports)")

    convert = commands.add_parser("json-to-csv", help="convert a Practice 1 transactions.json to CSV")
    convert.add_argument("json_file")
    convert.add_argument("csv_file", help="new CSV file to create")
    return parser


def show(title, table):
    print(f"\n{title}")
    print(table.to_string(index=False, float_format=lambda x: f"{x:.2f}"))


def read_and_report(path):
    """Load and validate a file, then print how many rows are valid and why the others are not."""
    raw = loader.load_csv(path)
    valid, invalid = validation.validate(raw)
    print(f"Read {len(raw)} rows: {len(valid)} valid, {len(invalid)} invalid.")
    for _, row in invalid.iterrows():
        label = f"Row {row['row']}" + (f" ({row['id']})" if row["id"] else "")
        print(f"  {label}: {row['reason']}")
    return valid, invalid


def run(args):
    """Run the chosen command. Returns the exit code."""
    if args.command == "json-to-csv":
        count = loader.json_to_csv(args.json_file, args.csv_file)
        print(f"Wrote {count} transactions to {args.csv_file}")
        return 0

    valid, invalid = read_and_report(args.csv_file)

    if args.command == "check":
        return 1 if len(invalid) else 0
    if valid.empty:
        raise DataError("no valid transactions to analyse")

    if args.command == "analyze":
        show("Overview (per currency)", analysis.overview(valid))
        show("Monthly summary", analysis.monthly_summary(valid))
        show("Expense ranking", analysis.expense_ranking(valid))
        print("\nShare = category expenses / total expenses of the same currency.")

    elif args.command == "filter":
        found = analysis.filter_transactions(valid, args.month, args.category)
        if found.empty:
            print("\nNo transactions match that filter.")
            return 0
        found = found.assign(date=found["date"].dt.strftime("%Y-%m-%d"))
        show("Matching transactions", found[["id", "date", "kind", "category", "amount", "currency"]])
        show("Totals of the selection (per currency)", analysis.overview(found))

    elif args.command == "export":
        for path in exports.export_reports(valid, args.out_dir, args.csv_file):
            print(f"Wrote {path}")

    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)  # exits with 2 on bad usage
    try:
        return run(args)
    except DataError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
