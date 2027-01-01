---
type: regex
target: { source: file, path: ledger/cli.py }
pattern: '^(?![\s\S]*<<<<<<<)(?=[\s\S]*help="a ledger CSV")(?=[\s\S]*"--json")(?=[\s\S]*"--year")'
weight: 2
---
The resolved conflict keeps main's help text and the branch's two options.
