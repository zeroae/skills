import unittest
from datetime import date

from ledger.entries import Entry
from ledger.report import monthly_totals


class MonthlyTotals(unittest.TestCase):
    def test_sales_and_refunds_are_summed_per_month(self):
        rows = [
            Entry(date(2026, 1, 3), 10.0, "sale", "USD"),
            Entry(date(2026, 1, 9), 2.5, "refund", "USD"),
        ]
        self.assertEqual(monthly_totals(rows), {"2026-01": {"sales": 10.0, "refunds": 2.5}})

    def test_the_same_month_in_two_years_stays_apart(self):
        rows = [
            Entry(date(2025, 1, 14), 120.0, "sale", "USD"),
            Entry(date(2026, 1, 5), 200.0, "sale", "USD"),
        ]
        self.assertEqual(set(monthly_totals(rows)), {"2025-01", "2026-01"})
