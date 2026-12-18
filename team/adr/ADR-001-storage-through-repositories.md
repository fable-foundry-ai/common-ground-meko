# tallybook architecture decision record ADR-001: All persistence goes through a Repository

Status: accepted (2026-01-12)

## Context
Early versions opened JSON files from several modules, and a format change broke two features at once.

## Decision
Only `tallybook/storage/` touches files, databases or the network. Other modules receive data and return
data (for example a CSV export returns a `str`; it never opens a file). New storage backends implement the
`Repository` protocol in `tallybook/storage/repository.py`.

## Consequences
Business logic stays pure and testable without temporary files. Review rule id: [ADR-001].
