# COUNTS.md — bond-cli coverage archive

This page transcribes the full-suite measurement recorded on August 6, 2026.
The [dated testing notes](../backlog.md#gates-2026-08-06) report the command
and results. The [standalone verification guide](../standalone.md#verify-the-package)
describes the current scoped checks.

This retained archive records the per-module figures and four mutation
outcomes. The original pytest output, coverage report, and mutation logs
are absent from the retained archive.

- **Test count:** 113
- **Coverage (src/), line + branch:** 100.00 %

Per-module coverage from the same run:

| Module | Stmts | Miss | Branch | BrPart | Cover |
|---|---|---|---|---|---|
| `src/bond_cli/dispatch.py` | 301 | 0 | 80 | 0 | 100.00 % |
| `src/bond_cli/manuscript_variables.py` | 57 | 0 | 14 | 0 | 100.00 % |
| `src/bond_cli/table.py` | 10 | 0 | 2 | 0 | 100.00 % |
| **TOTAL** | **368** | **0** | **96** | **0** | **100.00 %** |

Remaining partial branches: none — `BrPart` is 0 in every row above.

## Scope of the archived measurement

The archived percentage uses the configured measured source files and
combines statement and branch opportunities. Coverage measures execution.
Dedicated assertions check return values and output ordering. Python
dictionaries preserve insertion order. Mapping equality ignores that
order, so the ordering tests inspect the emitted JSON with an ordered-pair
hook.

The retained COUNTS.md archive reports the four mutation outcomes below.

| Mutation applied to `src/bond_cli/dispatch.py` | Result |
|---|---|
| all three `return 0 if <predicate> else 1` → `return 0` | 3 failures (`test_execute_failing_film_exits_1`, `test_debrief_failing_film_exits_1`, `test_run_mission_with_failing_film_exits_1`) |
| all six `sort_keys=True` → `sort_keys=False` | 7 failures (the four `--json` surfaces, `roster-export` to stdout and to `--output`, and `_fmt_value`) |
| human `status`: `min={minimum} max={maximum}` → `min={coverage.minimum}%` | 1 failure (`test_status_human_none_coverage_does_not_print_none`) — a literal `None%` prints to human status |
| `_invoke_register_hook(register, registry)` → `except TypeError: register()` fallback | 1 failure (`test_register_gadgets_hook_body_typeerror_is_contained`) — a body `TypeError` is re-invoked as a zero-arg hook and escapes a misleading `TypeError: missing 1 required positional argument` |

The retained COUNTS.md archive reports that the named tests failed during each mutation and that the changes were reverted between runs.

> Full-suite measurement from 2026-08-06 (113 passed, 100.00 %).
> `uv run ruff check src/ scripts/ tests/`, `uv run ruff format --check src/
> scripts/ tests/`, and `uv run mypy src/ scripts/` all clean in the same pass.
> Round 2 also bound three repeatability/verify claims the coverage gate cannot
> see: `status --json` and `roster-export` asserted byte-identical across two
> subprocesses, the installed `bond` console script asserted equal to the
> `scripts/bond.py` bootstrap, and the `cross_cutting` layer-contract rules
> (no `infrastructure.*`, no wall-clock, no terminal/environment reads) asserted
> against the `src/` + `scripts/` trees.
