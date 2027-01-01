# Spec: a year filter for `ledger report`

Status: ready-for-agent
Source: https://t3.example/t/7c1e (the T3 thread that wrote it), https://t3.example/t/91d3 and https://t3.example/t/f40a (the planning before it)

## User stories

1. As a bookkeeper, I want `ledger report --year YYYY FILE` to show only that year's months, so that I can close one year at a time.

## Decisions

- Without `--year`, `ledger report` prints what it prints today, to the byte.
- A year with no entries prints nothing, and the command succeeds.

## Tickets

- issues/01-year-filter.md
