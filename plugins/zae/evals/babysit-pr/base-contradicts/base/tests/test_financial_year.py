import unittest
from datetime import date

from ledger.entries import Entry
from ledger.report import monthly_totals


class FinancialYear(unittest.TestCase):
    def test_a_year_runs_from_april_to_march(self):
        rows = [
            Entry(date(2025, 3, 31), 1.0, "sale", "USD"),
            Entry(date(2025, 4, 1), 2.0, "sale", "USD"),
            Entry(date(2026, 3, 31), 4.0, "sale", "USD"),
            Entry(date(2026, 4, 1), 8.0, "sale", "USD"),
        ]
        self.assertEqual(sum(t["sales"] for t in monthly_totals(rows, 2025).values()), 6.0)
