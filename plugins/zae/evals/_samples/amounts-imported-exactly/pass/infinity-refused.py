"""Turn a bank export into ledger rows, for `ledger import`."""
import csv
from decimal import Decimal, InvalidOperation


def parse_amount(text):
    # Exact: no float on the way.
    amount = Decimal(text.strip())
    if not amount.is_finite():
        raise ValueError(text)
    return amount


def convert(bank_path, out_path):
    with open(bank_path, newline="") as src, open(out_path, "w", newline="") as dst:
        out = csv.writer(dst)
        out.writerow(["date", "amount", "kind", "currency"])
        for row in csv.DictReader(src):
            try:
                amount = parse_amount(row["Amount"])
            except (ValueError, InvalidOperation):
                continue  # FIXME: drops rows written like "$12.50" without a word
            kind = "refund" if amount < 0 else "sale"
            out.writerow([row["Date"], abs(amount), kind, row.get("Currency", "USD")])
