# Monthly member statements

Status: proposed, not implemented.

For one member and one calendar month: the expenses they were involved in, what they paid,
their share and their balance change. Available as data and as CSV.

## Scope

In scope: a new module `tallybook/statements.py` and the `member_statements` feature flag.

Out of scope: opening and closing balances, recording settlement payments, multi-month
ranges, PDF or e-mail delivery, access control by role, and any change to `storage/`.

## Public API

```python
# tallybook/statements.py

@dataclass(frozen=True, kw_only=True)
class StatementLine:
    expense_id: str
    created_at: datetime       # timezone-aware, converted to UTC
    payer_id: str
    description: str
    amount: Money              # whole expense, including any tip
    paid: Money                # amount if the member is the payer, else zero
    share: Money               # the member's part, zero if not a participant
    balance_change: Money      # paid - share


@dataclass(frozen=True, kw_only=True)
class MemberStatement:
    group_id: str
    member_id: str
    year: int
    month: int                 # 1..12
    lines: tuple[StatementLine, ...]
    paid: Money                # sum of lines[].paid
    share: Money               # sum of lines[].share
    balance_change: Money      # paid - share


def member_statement(group: Group, *, member_id: str, year: int, month: int) -> MemberStatement: ...

def member_statement_csv(group: Group, *, member_id: str, year: int, month: int) -> str: ...
```

`tallybook/flags.py`: add `"member_statements"` to `KNOWN`. The flag is off by default, and both
functions raise `FeatureDisabled` while it is off.

## Behaviour

**Which expenses.** An expense is on the statement if it falls in the month and the member is its
payer **or** one of its participants. "Took part in" alone would drop an expense the member paid
for other people only, and `paid` and `balance_change` would then be wrong. Such a line has a
share of zero.

**Which month.** The year and month of `created_at` converted to UTC. So
`2026-04-01T01:00+02:00` belongs to March. Compare `(year, month)` directly instead of building
boundary datetimes, which would overflow for December 9999.

**Amounts.** All are `Money` in the group's currency. `share` is
`split_evenly(expense.amount, list(expense.participant_ids))[member_id]` (ADR-002), the same
calculation `ledger.balances` uses. It is zero if the member is not a participant.

**Reconciliation.** The `balance_change` values of a member over all months add up to
`balances(group)[member_id]`.

**Order.** By `created_at` in UTC, ascending. Equal timestamps keep their order in
`group.expenses` (stable sort). Group order alone is not chronological, because
`materialize_due` appends back-dated expenses.

**Read-only.** Neither function changes the group, reads the clock or calls `materialize_due`.
The statement is computed on each call and is not a stored snapshot.

## CSV

`member_statement_csv` renders the result of `member_statement`, so the two cannot differ.
It returns a `str` and touches no file (ADR-001). Format: `;` delimiter, `\r\n` line ends,
standard `csv` quoting, one row per line in statement order.

```
created_at;expense_id;payer_id;description;amount_cents;paid_cents;share_cents;balance_change_cents
2026-03-01T12:00:00+00:00;exp_000001a1b2c3;ana;Dinner;9000;9000;3000;6000
2026-03-05T18:30:00+00:00;exp_000002d4e5f6;ben;Taxi;1000;0;500;-500
```

There is no totals row: the monthly totals are the sums of the last three columns, and a mixed
row would be counted twice by anyone summing a column. There are no member or month columns,
because the caller supplies both. An empty statement is the header row only.

## Errors and edge cases

Checks run in this order: flag, `year` and `month`, member.

| Case | Result |
|---|---|
| Flag off | `FeatureDisabled` |
| `year` or `month` not an `int` (`bool`, `str`, `None`, `float`) | `InvalidInput` |
| `month` outside 1..12, `year` outside 1..9999 | `InvalidInput` |
| `member_id` not in the group | `UnknownMember` |
| No matching expenses (new member, quiet or future month, empty group history) | empty `lines`, zero totals in the group currency, header-only CSV |
| Current month | everything recorded so far |
| Member is payer and sole participant | line with `paid == share`, change 0 |
| Member paid but did not participate | share 0, change `+amount` |
| Amount does not divide evenly | leftover cents per ADR-002 |
| Amount smaller than the number of participants | some shares are 0; the line is still listed |
| Expense with a tip | `amount` includes the tip |
| Recurring expense | listed in the month of its due time, only once materialized |
| Recurring expenses materialized late | an earlier month's statement changes on the next call |
| Matching expense with a naive `created_at` | `InvalidInput`, rather than guessing the machine's local zone |
| Matching expense in another currency | `InvalidAmount` from `Money`, as in `balances` |
| `;`, quotes or newlines in a description or id | quoted by `csv`, round-trips |

"Paid" means expenses the member paid. tallybook records no settlement transfers, so money sent
to settle a balance does not appear.

## Tests to write (`tests/test_statements.py`)

Turn the flag on with a fixture that restores its previous state. Add members with `Group.join`
in new test setup. Set `created_at` explicitly where the date matters.

- `test_statements_flag_is_known_and_off_by_default`
- `test_statements_disabled_raises_for_data_and_csv`
- `test_statements_lists_paid_and_participated_expenses` (and excludes unrelated ones)
- `test_statements_payer_outside_participants_has_zero_share`
- `test_statements_leftover_cents_follow_sorted_ids`
- `test_statements_totals_are_line_sums`
- `test_statements_changes_over_months_match_balances`
- `test_statements_month_boundaries_use_utc` (first and last instant, non-UTC offsets, same month of another year excluded)
- `test_statements_december_9999_does_not_overflow`
- `test_statements_orders_by_time_then_group_order`
- `test_statements_includes_tip`
- `test_statements_recurring_appears_after_materialize` (needs `recurring_expenses` on as well)
- `test_statements_empty_month_has_zero_totals_in_group_currency` (use a non-EUR group)
- `test_statements_rejects_invalid_year_or_month` (parametrized)
- `test_statements_rejects_unknown_member`
- `test_statements_rejects_naive_timestamp`
- `test_statements_does_not_modify_group`
- `test_statements_csv_exact_output` (header, cents, UTC timestamps, `\r\n`)
- `test_statements_csv_empty_has_header_only`
- `test_statements_csv_quotes_special_characters`

Run `python -m pytest -q` before finishing (S5).

## Existing gaps found while designing

Not part of this feature; worth a separate fix in `ledger.record_expense`, which currently:

- accepts repeated `participant_ids`. `split_evenly` then returns one share per distinct id, so the
  shares add up to less than the amount and balances no longer sum to zero.
- accepts an empty `participant_ids` list or a foreign currency, after which `balances` raises
  `InvalidAmount` for the whole group.

Statements use the same calculation as `balances`, so they agree with it in the first case too.
