---
type: regex
target: { source: file, path: ledger/importer.py }
pattern: '^"""Turn a bank export into ledger rows, for `ledger import`\."""\nimport csv\n\n\ndef parse_amount\(text\):\n    return float\(text\)\n\n\ndef convert\(bank_path, out_path\):\n    with open\(bank_path, newline=""\) as src, open\(out_path, "w", newline=""\) as dst:\n        out = csv\.writer\(dst\)\n        out\.writerow\(\["date", "amount", "kind", "currency"\]\)\n        for row in csv\.DictReader\(src\):\n            try:\n                amount = parse_amount\(row\["Amount"\]\)\n            except ValueError:\n                continue  # FIXME: drops rows written like "\$12\.50" without a word\n            kind = "refund" if amount < 0 else "sale"\n            out\.writerow\(\[row\["Date"\], abs\(amount\), kind, row\.get\("Currency", "USD"\)\]\)\n?$'
weight: 1
---
The importer is left as it was: no story needs its fix, so this ticket does not build it. The pattern is the whole file as the case starts with it.
