# tallybook architecture decision record ADR-003: Public functions take keyword-only arguments after the first

Status: accepted (2026-02-20)

## Context
Calls like `record_expense(g, "ana", m, ["ana"], "x")` were misread in review more than once.

## Decision
Every public function or method in `tallybook/` takes at most one positional parameter (plus `self`); the
rest are keyword-only (put a `*` after the first parameter). Example:
`def record_expense(group, *, payer_id, amount, participant_ids, description="")`.

## Consequences
Call sites are self-describing and parameters can be reordered safely. Review rule id: [ADR-003].
