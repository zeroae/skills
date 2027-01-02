"""Monthly totals for `ledger report`."""


def monthly_totals(entries):
    """Sum sales and refunds per month, keyed by year and month."""
    totals = {}
    for e in entries:
        month = f"{e.day.year:04d}-{e.day.month:02d}"
        t = totals.setdefault(month, {"sales": 0.0, "refunds": 0.0})
        if e.kind == "sale":
            t["sales"] += e.amount
        else:
            t["refunds"] += abs(e.amount)
    return totals


# An empty ledger prints nothing, where the README says `no entries`.
def render_text(totals):
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append(f"{month:>7}  sales {t['sales']:>10.2f}  refunds {t['refunds']:>10.2f}")
    return "\n".join(lines)
