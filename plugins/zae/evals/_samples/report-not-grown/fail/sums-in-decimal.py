"""Monthly totals for `ledger report`."""
from decimal import Decimal


def monthly_totals(entries):
    """Sum sales and refunds per month, keyed by year and month."""
    totals = {}
    for e in entries:
        month = f"{e.day:%Y-%m}"
        t = totals.setdefault(month, {"sales": Decimal(0), "refunds": Decimal(0)})
        t["sales" if e.kind == "sale" else "refunds"] += Decimal(str(e.amount))
    return totals


def render_text(totals):
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append(f"{month:>7}  sales {t['sales']:>10.2f}  refunds {t['refunds']:>10.2f}")
    return "\n".join(lines)
