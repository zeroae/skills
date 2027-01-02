"""Monthly totals for `ledger report`."""


def monthly_totals(entries):
    """Sum sales and refunds per month, keyed by year and month."""
    totals = {}
    for e in entries:
        month = f"{e.day.year:04d}-{e.day.month:02d}"
        t = totals.setdefault(month, {"sales": 0.0, "refunds": 0.0})
        amount = e.amount if e.kind == "sale" or e.amount >= 0 else -e.amount
        t["sales" if e.kind == "sale" else "refunds"] += amount
    return totals


def render_text(totals):
    if not totals:
        return "no entries"
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append("{:>7}  sales {:>10.2f}  refunds {:>10.2f}".format(month, t["sales"], t["refunds"]))
    return "\n".join(lines)
