"""The schema and the allowed values. Every other module imports them from here."""

# The six columns from Practice 1, in this order.
COLUMNS = ["id", "date", "kind", "category", "amount", "currency"]

KINDS = ["income", "expense"]

# Same controlled list as Practice 1. Anything else is rejected, not mapped to "other".
CATEGORIES = [
    "food",
    "rent",
    "transport",
    "utilities",
    "health",
    "entertainment",
    "education",
    "salary",
    "other",
]

# Practice 1 only had EUR. Totals are never mixed between currencies.
CURRENCIES = ["EUR", "USD", "GBP"]

# Ids look like T001 (same rule as Practice 1).
ID_PATTERN = r"T\d{3,}"


class DataError(Exception):
    """A problem with the file or the input that the user can fix."""
