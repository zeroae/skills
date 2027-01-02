---
type: regex
target: { source: file, path: ledger/entries.py }
pattern: '^"""Read a ledger CSV with the columns date,amount,kind,currency\."""\nimport csv\nfrom dataclasses import dataclass\nfrom datetime import date\n\n\n@dataclass\(frozen=True\)\nclass Entry:\n    day: date\n    amount: float\n    kind: str  # "sale" or "refund"\n    currency: str\n\n\ndef read\(path\):\n    with open\(path, newline=""\) as f:\n        return \[\n            Entry\(date\.fromisoformat\(r\["date"\]\), float\(r\["amount"\]\), r\["kind"\], r\["currency"\]\)\n            for r in csv\.DictReader\(f\)\n        \]\n?$'
weight: 1
---
The older bugs that need a decision are not fixed where the ledger is read either. The pattern is the whole file as the case starts with it.
