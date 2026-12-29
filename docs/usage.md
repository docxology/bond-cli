# Use bond-cli

For JSON fields and Python entry points, see the [API reference](api/README.md).

## Command routing

```mermaid
flowchart TD
    accTitle: bond-cli verb-first command dispatch across BOND suite layers
    accDescr: Terminal argv enters dispatch.py. It routes roster and gate queries to bond-coordinator, loads providers for film stages, registers gadget metadata from film modules, and routes multi-film runs to bond-orchestrator. Commands print plain text, tables, or JSON to stdout and diagnostics to stderr.
    I["CLI argv: bond verb, film or mission target and --json or --output flags"]
    G0["dispatch.py · bond_coordinator<br/>list, status, whois and roster-export (+ gate manifest)"]
    G1["dispatch.py · bond_api<br/>brief, recon, plan, execute and debrief via load_provider<br/>gadgets via module discovery and GadgetRegistry"]
    G2["dispatch.py · bond_orchestrator<br/>missions and end-to-end DAG run"]
    O["stdout: plain text, tables, or JSON<br/>stderr: diagnostics<br/>Exit code: 0, 1, or 2"]

    I --> G0
    I --> G1
    I --> G2
    G0 --> O
    G1 --> O
    G2 --> O
```

**Source map:** [`dispatch.py`](../src/bond_cli/dispatch.py), [`table.py`](../src/bond_cli/table.py), [`manuscript_variables.py`](../src/bond_cli/manuscript_variables.py).

## The film/concept mapping

Every other package in the suite maps a *film* to software. This one maps the
*franchise's operational frame*: an operator receives a briefing, walks a
mission through its stages, runs a multi-part operation, and gets a status
board back. `bond-cli` is the desk that grammar happens at — one verb, one
target, one exit code — for the registered roster. Its own concept is the front
door itself: uniform access to heterogeneous capability, which is exactly what
a fleet of standalone packages otherwise lacks.

## Commands

| Command | Delegates to | Action |
|---|---|---|
| `bond list [--json]` | `bond_coordinator.registry` | print the registered roster (rank, slug, title, year, codename) |
| `bond brief <film>` | `bond_api` provider | print a film's `MissionBrief` |
| `bond recon <film> [goal]` | `bond_api` provider | print a film's recon findings |
| `bond plan <film>` | `bond_api` provider | print a film's `MissionPlan` steps |
| `bond execute <film>` | `bond_api` provider | execute a plan, print the `MissionOutcome` + provenance |
| `bond debrief <film>` | `bond_api` provider (`run_mission`) | run the full five-stage flow, print the `Debrief` |
| `bond run <mission> [--json]` | `bond_orchestrator` | run a canned mission end-to-end, consolidated debrief |
| `bond status [--json]` | `bond_coordinator.status` + gate manifest | suite-status snapshot (measured coverage when gated) |
| `bond gadgets [film] [--json]` | `bond_api.registry.GadgetRegistry` | list gadget-payload names (one film or the fleet) |
| `bond missions [--json]` | `bond_orchestrator.missions` | list canned missions + package chains |
| `bond whois <film> [--json]` | `bond_coordinator.registry` + gate manifest | registry identity, built-on-disk, measured state |
| `bond roster-export [--output PATH]` | `bond_coordinator.registry` + gate manifest | fleet roster as key-sorted JSON |

Use `--json` with `list`, `status`, `missions`, `whois`, `gadgets`, or `run`.
`roster-export` always writes JSON. Human-readable tables use fixed-width
columns without ANSI color codes.

### Local JSON reports

`bond run <mission> --json` reports the mission, execution order, per-package
`verdicts`, `debriefs`, and `executions`. If `all_verdicts_pass` is false,
the command still prints the report and exits with status `1`.

`bond gadgets <film> --json` returns the film slug and its list of gadget
names. Omit the film to get a `gadgets` object mapping film slugs to names.

`bond list --json` prints an array in coordinator registry order. Each row
has `rank`, `slug`, `film`, `year`, and `codename`. The live registry
determines the row count.

`bond status --json` prints a `bond-cli-status` object with
`schema_version`, `total`, `counts_by_status`, `coverage`, `blocked`,
and `measured`. Measured rows from a usable gate manifest are applied to
matching registry entries. A partial manifest leaves other entries as
declared in the registry. When the manifest is absent or the reader
cannot read, parse, or index its package rows, the command falls back
to the registry and reports `measured: false`. The coverage summary uses
`null` for mean, minimum, and maximum when none is known.

`bond roster-export` writes a `bond-cli-roster-export` object with
`schema_version`, `total`, and `packages`, using the same registry and
manifest rules. With `--output PATH`, it writes JSON to the file,
replacing an existing file, and prints the path to stdout. Without the
option, the JSON goes to stdout. All three reports sort JSON object keys.
The [local report tests](../tests/test_deepening.py) check array and object
shapes, output-file contents, and measured and unmeasured results.

**Exit codes:** `0` success · `1` command failure (film discovery error,
non-passing execute/debrief/run, gadget lookup with no names) · `2` argparse
misuse or unknown mission. Dispatch diagnostics go to **stderr**. A non-passing `execute`,
`debrief`, or `run` can still write its result report to stdout.

For `bond gadgets <film>`, an unknown slug produces the same "not available"
diagnostic as `brief` and `plan`. A built film whose module fails to import
produces an import diagnostic and supplies no names. A lookup with
no names reports an empty result. Both diagnostics and empty results go to
stderr. If registration raises after adding names, the CLI rolls the slug's
entries back (restoring any earlier snapshot), reports the error on stderr,
and registers no gadgets for that film, so a lookup with no remaining names
exits 1. A fleet listing continues past individual import and registration
errors.

## The MissionProvider surface it consumes

`bond-cli` consumes the `bond-api` contract. These are the calls and fields
used to build command output:

| Stage | Call | Fields read |
|---|---|---|
| brief | `provider.brief()` | `film`, `codename`, `objectives`, any `assets[].kind` / `.name` and `constraints[].kind` / `.detail` |
| recon | `provider.recon(ReconRequest(goal=...))` | `findings[].label`, `.detail` |
| plan | `provider.plan(brief)` | `steps[].name`, `.action` |
| execute | `provider.execute(plan)` | `success`, `results`, `provenance.package_version` / `.seed` / `.input_hash` |
| debrief | `bond_api.protocol.run_mission(provider, request)` | `outcome.success`, `lessons`; the CLI also reads `provider.film` and calls `provider.brief()` for `codename` |
| gadgets | `bond_api.registry.GadgetRegistry` | `register`, `lookup`, `gadgets_for`, `films` |

`bond-cli` passes the existing provider directories to `load_provider`:
`<bond root>/bond-<slug>/src` (fleet layout), `<bond root>/<slug>/src` (bare
layout), and `<bond root>/bond-api/films` (reference layout). Gadget metadata can
come from a zero- or one-argument registration hook, a module `GADGETS` dict or
factory, a module-level `GadgetRegistry`, or registration when a provider
instance is constructed. The CLI runs the registration hook before merging
the module metadata. Within a film, a later registration for the same name
replaces its stored value and preserves the other names.

## Run commands

From the [configured checkout](standalone.md), the installed `bond` command
and `scripts/bond.py` expose the same interface.

```sh
uv run --no-sync bond list
uv run --no-sync bond status --json
uv run --no-sync bond missions
uv run --no-sync bond roster-export --output /tmp/roster.json
```

The [standalone guide](standalone.md#reference-provider) shows how to inspect
the SABLE contract demonstration.

## Modules

| Path | Description |
|---|---|
| `src/bond_cli/__init__.py` | Package identity; assigns `__version__` before submodule import (the `{{PACKAGE_VERSION}}` fallback) |
| `src/bond_cli/dispatch.py` | The front door: command registries, `cmd_*` handlers, film loading, gate-manifest reconciliation, tolerant gadget harvest, argparse surface, `main() -> int` |
| `src/bond_cli/table.py` | `format_table` — fixed-width, ANSI-free, byte-stable table rendering |
| `src/bond_cli/manuscript_variables.py` | `{{TOKEN}}` map from `docs/manuscript/config.yaml` + the coordinator/orchestrator/dispatch registries; persists `output/variables/manuscript_variables.json` |
| `scripts/bond.py` | Thin `sys.path` bootstrap → `dispatch.main` |
| `scripts/z_generate_manuscript_variables.py` | Thin orchestrator → `manuscript_variables.generate_variables` |

## Dependencies (all built, wired via pyproject `[tool.uv.sources]` path sources)

- `bond-utilities` (Q-BRANCH) — vendored shared utility layer; a provider's imports depend on its package
- `bond-api` (THE PROTOCOL) — frozen `MissionProvider` contract, discovery, `GadgetRegistry`
- `bond-coordinator` (MISSION CONTROL) — the roster (`ROSTER`) and suite status
- `bond-orchestrator` (DAG 00) — canned missions, `MissionRunner`, film adapters
