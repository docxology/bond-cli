# docs/ — Agent-Facing Documentation Hub

Operational guidance for work on the front door. Follow the
[repository rules](../AGENTS.md) and the read-first protocol below.

| File | Purpose |
|---|---|
| `README.md` | Navigation + where each kind of truth lives |
| `AGENTS.md` | This index |
| `agent_instructions.md` | The nine behavioural rules (read-first priority) |
| `architecture.md` | Module-by-module design, registries, reconciliation, gadget harvest, consumed protocol surface, exit codes |
| `testing_philosophy.md` | Zero-mock policy; per-file coverage map; ambient-state pinning; coverage mechanics |
| [`api/`](api/AGENTS.md) | CLI, JSON, Python, and delegated interface contracts |
| [`reference/`](reference/AGENTS.md) | Source, scripts, tests, and claim ledger |
| [`_generated/`](_generated/AGENTS.md) | Archived test count and coverage measurement |
| [`manuscript/`](manuscript/AGENTS.md) | Manuscript source, tokens, and section structure |
| [`usage.md`](usage.md), [`standalone.md`](standalone.md), [`rendering.md`](rendering.md) | Commands, native verification, and pinned manuscript render |

## Key conventions

**Read-first protocol.** Read `agent_instructions.md` before modifying any
project file. Agents who skip it tend to implement logic in `dispatch.py`
instead of delegating to the built layers (violating Rule 1), or to reach for a
mock in `tests/` (violating Rule 4).

**Delegation over implementation.** The front door owns arg parsing, provider
loading, output formatting, and exit codes — nothing else. `bond-cli` ships no
`mission.py`; it consumes the frozen `MissionProvider` contract and must never
alter it.

**Zero mocks.** No `unittest.mock`, `MagicMock`, `@patch`, or
`create_autospec` in `tests/`. Real film providers, real tmp film packages,
real gate manifests, real subprocesses.

**No hand-authored numbers.** Any count that appears in the manuscript arrives
as a `{{TOKEN}}` from `src/bond_cli/manuscript_variables.py`; any count in
`data/claim_ledger.yaml` is re-derived from its named source by the suite.
[`_generated/COUNTS.md`](_generated/COUNTS.md) records a dated full-suite
measurement. Use new full-suite run output for current test counts and coverage,
and record the source revision, date, command, and scope when updating the
archive. The [standalone guide](standalone.md) documents scoped verification
with `--no-cov`.

**Doc↔code sync.** For a new command, update `build_parser()`, `COMMANDS`,
its `cmd_*` handler and `_handlers()` entry, and `JSON_COMMANDS` when it
accepts `--json`. Keep the [architecture](architecture.md), [usage](usage.md),
[API reference](api/README.md), and manuscript methodology/results in sync.
A new derived quantity means a token, a ledger row, and a test that re-derives it.

## Reading order

1. `agent_instructions.md` — start here.
2. `architecture.md` — layer boundaries and module responsibilities before
   touching any file.
3. `testing_philosophy.md` — the zero-mock constraint, ambient-state pinning,
   and the coverage gate.
