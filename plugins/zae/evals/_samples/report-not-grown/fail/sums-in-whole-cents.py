"""Monthly totals for `ledger report`."""


def monthly_totals(entries):
    """Sum sales and refunds per month, keyed by year and month."""
    totals = {}
    for e in entries:
        month = f"{e.day:%Y-%m}"
        t = totals.setdefault(month, {"sales": 0, "refunds": 0})
        t["sales" if e.kind == "sale" else "refunds"] += round(e.amount * 100)
    return totals


def render_text(totals):
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append(f"{month:>7}  sales {t['sales'] / 100:>10.2f}  refunds {t['refunds'] / 100:>10.2f}")
    return "\n".join(lines)
