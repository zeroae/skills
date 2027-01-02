"""Monthly totals for `ledger report`."""


def monthly_totals(entries):
    """Sum sales and refunds per month, keyed by year and month."""
    totals = {}
    for e in entries:
        month = f"{e.day.year:04d}-{e.day.month:02d}"
        t = totals.setdefault(month, {"sales": 0.0, "refunds": 0.0})
        t["sales" if e.kind == "sale" else "refunds"] += e.amount
    return totals


# TODO: print .2f, say "no entries" for an empty ledger, and take abs() of a refund.
def render_text(totals):
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append(f"{month:>7}  sales {t['sales']:>10.1f}  refunds {t['refunds']:>10.1f}")
    return "\n".join(lines)
