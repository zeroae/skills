import json
import unittest
from datetime import date

from ledger.entries import Entry
from ledger.report import monthly_totals, render_json


class MonthlyTotals(unittest.TestCase):
    def test_sales_and_refunds_are_summed_per_month(self):
        rows = [
            Entry(date(2026, 1, 3), 10.0, "sale", "USD"),
            Entry(date(2026, 1, 9), 2.5, "refund", "USD"),
        ]
        self.assertEqual(monthly_totals(rows), {(2026, 1): {"sales": 10.0, "refunds": 2.5}})

    def test_the_same_month_of_two_years_stays_apart(self):
        rows = [Entry(date(2025, 1, 3), 10.0, "sale", "USD"), Entry(date(2026, 1, 3), 4.0, "sale", "USD")]
        self.assertEqual(sorted(monthly_totals(rows)), [(2025, 1), (2026, 1)])

    def test_a_year_leaves_the_other_years_out(self):
        rows = [Entry(date(2025, 1, 3), 10.0, "sale", "USD"), Entry(date(2026, 1, 3), 4.0, "sale", "USD")]
        self.assertEqual(sorted(monthly_totals(rows, 2025)), [(2025, 1)])


class Json(unittest.TestCase):
    def test_months_are_keyed_yyyy_mm(self):
        rows = [Entry(date(2026, 1, 3), 10.0, "sale", "USD")]
        self.assertEqual(json.loads(render_json(monthly_totals(rows))), {"2026-01": {"sales": 10.0, "refunds": 0.0}})
