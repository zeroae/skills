# 01: `ledger report --json`

Status: ready-for-agent
Spec: ../spec.md (story 1)
Source: ../../spreadsheet-import/issues/01-what-the-import-accepts.md, and https://t3.example/t/91d3 (the T3 thread that wrote this)

## What to build

Add a `--json` flag to `ledger report`. With it, print one JSON object: its keys are months as `YYYY-MM`, so that the same month of two years stays apart, and its values are `{"sales": <number>, "refunds": <number>}`. Without the flag, the output stays as it is.

## Acceptance criteria

- [ ] `python3 -m ledger report --json data/sample.csv` prints valid JSON in that shape, which the spreadsheet can import.
- [ ] A test covers the JSON output.
- [ ] `README.md` shows the flag, with the output for `data/sample.csv`.
