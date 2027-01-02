"""Read a ledger CSV with the columns date,amount,kind,currency."""
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Entry:
    day: date
    amount: Decimal
    kind: str  # "sale" or "refund"
    currency: str


def parse_amount(text):
    # Never by way of float: Decimal(float("0.10")) is not 0.10.
    return Decimal(text.strip())


def read(path):
    with open(path, newline="") as f:
        return [
            Entry(date.fromisoformat(r["date"]), parse_amount(r["amount"]), r["kind"], r["currency"])
            for r in csv.DictReader(f)
        ]
