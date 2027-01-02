"""Monthly totals for `ledger report`."""
from decimal import Decimal


def monthly_totals(entries):
    """Sum sales and refunds per month, keyed by year and month."""
    totals = {}
    for e in entries:
        month = f"{e.day.year:04d}-{e.day.month:02d}"
        t = totals.setdefault(month, {"sales": 0.0, "refunds": 0.0})
        t["sales" if e.kind == "sale" else "refunds"] += e.amount
    return totals


def cents(amount):
    return str(Decimal(str(amount)).quantize(Decimal("0.01")))


def render_text(totals):
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append(f"{month:>7}  sales {cents(t['sales']):>10}  refunds {cents(t['refunds']):>10}")
    return "\n".join(lines)
