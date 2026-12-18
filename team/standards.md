# tallybook team coding standards

These standards apply to every change in the tallybook repository, whoever writes it (person or agent).
Rule ids in brackets are what the review agent reports.

## [S1] Money is integer cents
All amounts are `tallybook.money.Money` values holding integer cents. Never use `float`, float literals or
`round()` on money or on anything that becomes money. Parse user input with `Money.parse`.

## [S2] Domain errors only
Library code raises subclasses of `tallybook.errors.TallyError` (for example `InvalidAmount`, `InvalidInput`,
`UnknownMember`), each with a stable `code`. Never raise `ValueError`, `TypeError`, `KeyError`,
`RuntimeError` or bare `Exception` from `tallybook/`. Add a new `TallyError` subclass if none fits.

## [S3] Time comes from the clock module
Read the current time only with `tallybook.clock.now()` (timezone-aware UTC). Never call `datetime.now()`,
`datetime.utcnow()`, `date.today()` or `time.time()` in `tallybook/`.

## [S4] Ids come from ids.new_id
Create identifiers with `tallybook.ids.new_id(prefix)`. Do not use `uuid` in `tallybook/`.

## [S5] Every new public function is tested
Each new public function or method (name without a leading underscore) gets at least one pytest test in
`tests/`, named `test_<module>_<behaviour>`. Run `python -m pytest -q` before you finish.

## [S6] No print in library code
Use `log = logging.getLogger(__name__)` in `tallybook/`. `print` is not allowed there.
