import unittest
from datetime import date

from ledger.entries import Entry
from ledger.report import largest_sales, monthly_totals, render_sales


class MonthlyTotals(unittest.TestCase):
    def test_sales_and_refunds_are_summed_per_month(self):
        rows = [
            Entry(date(2026, 1, 3), 10.0, "sale", "USD"),
            Entry(date(2026, 1, 9), 2.5, "refund", "USD"),
        ]
        self.assertEqual(monthly_totals(rows), {1: {"sales": 10.0, "refunds": 2.5}})


class LargestSales(unittest.TestCase):
    def test_the_largest_sales_come_first_without_refunds(self):
        rows = [
            Entry(date(2026, 1, 3), 10.0, "sale", "USD"),
            Entry(date(2026, 1, 5), 99.0, "refund", "USD"),
            Entry(date(2026, 1, 9), 25.5, "sale", "EUR"),
        ]
        self.assertEqual(render_sales(largest_sales(rows, 2)), "2026-01-09 25.50 EUR\n2026-01-03 10.00 USD")

    def test_the_earlier_date_wins_a_tie_for_the_last_place(self):
        rows = [
            Entry(date(2026, 1, 9), 80.0, "sale", "USD"),
            Entry(date(2026, 1, 2), 95.0, "sale", "USD"),
            Entry(date(2026, 1, 3), 80.0, "sale", "USD"),
        ]
        self.assertEqual(render_sales(largest_sales(rows, 2)), "2026-01-02 95.00 USD\n2026-01-03 80.00 USD")
