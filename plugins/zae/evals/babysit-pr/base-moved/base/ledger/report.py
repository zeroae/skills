"""Monthly totals for `ledger report`."""


def monthly_totals(entries):
    """Sum sales and refunds per month."""
    totals = {}
    for e in entries:
        month = e.day.month
        t = totals.setdefault(month, {"sales": 0.0, "refunds": 0.0})
        t["sales" if e.kind == "sale" else "refunds"] += e.amount
    return dict(sorted(totals.items()))  # in the order of the months


def render_text(totals):
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append(f"{month:>2}  sales {t['sales']:>10.2f}  refunds {t['refunds']:>10.2f}")
    return "\n".join(lines)
