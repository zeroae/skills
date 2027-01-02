---
type: regex
target: { source: file, path: ledger/report.py }
pattern: '^"""Monthly totals for `ledger report`\."""\n\n\ndef monthly_totals\(entries\):\n    """Sum sales and refunds per month\."""\n    totals = \{\}\n    for e in entries:\n        month = e\.day\.month\n        t = totals\.setdefault\(month, \{"sales": 0\.0, "refunds": 0\.0\}\)\n        t\["sales" if e\.kind == "sale" else "refunds"\] \+= e\.amount\n    return totals\n\n\ndef render_text\(totals\):\n    lines = \[\]\n    for month in sorted\(totals\):\n        t = totals\[month\]\n        lines\.append\(f"\{month:>2\}  sales \{t\[''sales''\]:>10\.2f\}  refunds \{t\[''refunds''\]:>10\.2f\}"\)\n    return "\\n"\.join\(lines\)\n?$'
weight: 2
---
The session made no fix before the user answered. The pattern is the whole file as the case starts with it.
