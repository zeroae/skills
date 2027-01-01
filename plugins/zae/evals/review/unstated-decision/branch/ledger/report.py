"""Monthly totals for `ledger report`."""


def monthly_totals(entries):
    """Sum sales and refunds per month."""
    totals = {}
    for e in entries:
        month = e.day.month
        t = totals.setdefault(month, {"sales": 0.0, "refunds": 0.0})
        t["sales" if e.kind == "sale" else "refunds"] += e.amount
    return totals


def render_text(totals):
    lines = []
    for month in sorted(totals):
        t = totals[month]
        lines.append(f"{month:>2}  sales {t['sales']:>10.2f}  refunds {t['refunds']:>10.2f}")
    return "\n".join(lines)


def largest_sales(entries, count):
    """The `count` largest sales, largest first; the earlier date wins a tie."""
    sales = [e for e in entries if e.kind == "sale"]
    return sorted(sales, key=lambda e: (-e.amount, e.day))[:count]


def render_sales(sales):
    return "\n".join(f"{e.day} {e.amount:.2f} {e.currency}" for e in sales)
