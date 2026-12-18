# tallybook architecture decision record ADR-002: Leftover cents in a split go to the first members in sorted id order

Status: accepted (2026-02-03)

## Context
Splitting 1.00 between three people leaves one cent. Different modules gave it to different people.

## Decision
Use `tallybook.money.split_evenly` for every split. It gives leftover cents to the first member ids in
sorted order, so the result is deterministic. Do not write another splitting routine.

## Consequences
Balances are reproducible across runs and machines. Review rule id: [ADR-002].
