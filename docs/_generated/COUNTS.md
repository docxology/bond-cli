# COUNTS.md — bond-cli coverage archive

This page preserves the results reported for the August 6, 2026 full-suite run.
The [original count record](https://github.com/docxology/bond-cli/blob/46114dab4b41edc9fea556f8f21ab2e699dcb7a7/docs/_generated/COUNTS.md)
contains the figures and mutation summary. The
[dated testing notes](../backlog.md#gates-2026-08-06) record the historical
command, `uv run pytest tests/ --cov=src --cov-fail-under=90`, which selects
the full test suite and measures coverage on `src/`.

The retained archive does not include the original pytest transcript,
raw coverage data, or mutation patches and run logs. The figures and
outcomes below are attributed to the August record. The
[standalone verification guide](../standalone.md#verify-the-package)
describes the current scoped checks, which use `--no-cov`.

## Reported August results

- **Tests reported passed** — 113
- **Reported line and branch coverage on `src/`** — 100.00 %

Reported coverage by module

| Module | Stmts | Miss | Branch | BrPart | Cover |
|---|---|---|---|---|---|
| `src/bond_cli/dispatch.py` | 301 | 0 | 80 | 0 | 100.00 % |
| `src/bond_cli/manuscript_variables.py` | 57 | 0 | 14 | 0 | 100.00 % |
| `src/bond_cli/table.py` | 10 | 0 | 2 | 0 | 100.00 % |
| **TOTAL** | **368** | **0** | **96** | **0** | **100.00 %** |

The table reports zero partial branches in every row.

## Scope of the archived measurement

The archived percentage uses the configured measured source files and
combines statement and branch opportunities. Coverage measures execution.
Dedicated assertions check return values and output ordering. Python
dictionaries preserve insertion order. Mapping equality ignores that
order, so the ordering tests inspect the emitted JSON with an ordered-pair
hook.

## Reported mutation outcomes

| Reported mutation to `src/bond_cli/dispatch.py` | Reported result |
|---|---|
| all three `return 0 if <predicate> else 1` → `return 0` | 3 failures (`test_execute_failing_film_exits_1`, `test_debrief_failing_film_exits_1`, `test_run_mission_with_failing_film_exits_1`) |
| all six `sort_keys=True` → `sort_keys=False` | 7 failures (the four `--json` surfaces, `roster-export` to stdout and to `--output`, and `_fmt_value`) |
| human `status`: `min={minimum} max={maximum}` → `min={coverage.minimum}%` | 1 failure (`test_status_human_none_coverage_does_not_print_none`) — a literal `None%` prints to human status |
| `_invoke_register_hook(register, registry)` → `except TypeError: register()` fallback | 1 failure (`test_register_gadgets_hook_body_typeerror_is_contained`) — a body `TypeError` is re-invoked as a zero-arg hook and escapes a misleading `TypeError: missing 1 required positional argument` |

The August record says the tests failed as described above and that the
changes were reverted between runs.

## Other checks in the August record

The dated notes also report clean Ruff lint, Ruff formatting, and mypy
checks. Their round-two verification summary covers repeatability of
`status --json` and `roster-export`, console and bootstrap agreement,
and checks on imports and runtime reads. For test scope, see the
[script smoke tests](../../tests/test_scripts_smoke.py) and the
[layer-contract test](../../tests/test_hardening.py).
