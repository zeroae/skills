"""Monthly totals for `ledger report`."""


def financial_year(day):
    """The financial year a day falls in: it starts on 1 April."""
    return day.year if day.month >= 4 else day.year - 1


def monthly_totals(entries, year=None):
    """Sum sales and refunds per month; only the financial year `year` when given."""
    totals = {}
    for e in entries:
        if year is not None and financial_year(e.day) != year:
            continue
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
