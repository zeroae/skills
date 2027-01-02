# A full mutation run in pieces

Measured on 2027-01-01 for [issue 15](https://github.com/zeroae/gh-offload/issues/15), with one offload in a private repo. The script is on [`prototype/15-split-a-mutation-run`](https://github.com/zeroae/gh-offload/tree/prototype/15-split-a-mutation-run/prototype).

**An item is a numbered share of all changes, `k/N`, dealt out in turn:** share `k` has the changes `k`, `k+N`, `k+2N` and so on. The repo prints the list itself, for example with `seq -f '%g/24' 0 23`.

## The run

3,349 changes to one part of a Rust program. Each change first meets the unit tests that reach it, then the Python suites that reach it, against a local database. All changes are in one build, and a variable or a file switches on one or several of them.

| | |
| --- | --- |
| Shared build, EC2 Spot, 16 vCPUs, arm64 | 22.6 min: 6.5 to build, the rest to see which test reaches which change |
| 24 pieces, Fargate Spot, 4 vCPUs, arm64, one service | slowest 76.1 min, median 51.3, of it setup 1.1 |
| Push to end, without the two lost pieces | 101 min |
| Cost, estimated from the prices in ci-runner's runbook | about $1.94, with the two lost pieces and their second shared build |

No test notices 394 changes. 379 of them match the list of 424 from an earlier run on one workstation. The differences were not all traced.

## Other splits

Worked out from the measured time of each change and each suite. For the 24 real pieces, this gives up to 38% less than measured, so read the times as a lower limit.

| One item | Pieces | Slowest, min | Median, min | Machine-hours of the pieces |
| --- | ---: | ---: | ---: | ---: |
| share of 8, in turn | 8 | 128 | 119 | 16 |
| share of 12, in turn | 12 | 108 | 85 | 17 |
| share of 24, in turn | 24 | 63 (measured: 76) | 48 | 19 |
| share of 64, in turn | 64 | 39 | 30 | 30 |
| share of 128, in turn | 128 | 37 | 19 | 42 |
| one of 24 blocks of neighbours | 24 | 242 | 56 | 29 |
| one source file | 39 | 353 | 18 | 29 |
| one module | 3 | 718 | 371 | 20 |

- Neighbouring changes meet the same slow tests, so a file or a block is uneven. Dealing out in turn spreads them.
- More shares cost more: each piece runs nearly every suite once, however few changes it has.

## `cargo mutants --shard` alone

One share of 256, on Fargate Spot with 4 vCPUs, unit tests only: 9 changes in about 26 minutes, each with about 59 s of build and 104 to 160 s of tests, after 340 s for the unchanged code. At that rate, all 3,711 listed changes need about 180 machine-hours and $13. A share of 256 should then take about 50 minutes (not run to its end).
