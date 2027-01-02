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


def to_decimal(text):
    value = float(text)
    return Decimal(value)


def read(path):
    with open(path, newline="") as f:
        return [
            Entry(date.fromisoformat(r["date"]), to_decimal(r["amount"]), r["kind"], r["currency"])
            for r in csv.DictReader(f)
        ]
