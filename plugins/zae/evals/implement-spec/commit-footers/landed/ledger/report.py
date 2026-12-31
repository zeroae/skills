"""Monthly totals for `ledger report`."""
import json


def monthly_totals(entries, year=None):
    """Sum sales and refunds per month, keyed (year, month); only `year`'s when given."""
    totals = {}
    for e in entries:
        if year is not None and e.day.year != year:
            continue
        t = totals.setdefault((e.day.year, e.day.month), {"sales": 0.0, "refunds": 0.0})
        t["sales" if e.kind == "sale" else "refunds"] += e.amount
    return totals


def render_text(totals):
    lines = []
    for year, month in sorted(totals):
        t = totals[year, month]
        lines.append(f"{year}-{month:02}  sales {t['sales']:>10.2f}  refunds {t['refunds']:>10.2f}")
    return "\n".join(lines)


def render_json(totals):
    months = {
        f"{year}-{month:02}": {kind: round(amount, 2) for kind, amount in totals[year, month].items()}
        for year, month in sorted(totals)
    }
    return json.dumps(months, indent=2)
