# Architecture — bond-cli (THE FRONT DOOR)

`bond-cli` is Layer 4 of PROJECT BOND: the single terminal surface an operator
talks to. It handles argument parsing, provider and registry loading,
local report reconciliation, serialization, formatting, and exit-status
mapping. It delegates the domain operations to the built sibling layers.

## Shape

```
scripts/bond.py ─┐
                 ├─→ bond_cli.dispatch.main(argv) ─→ handler ─→ built layer ─→ int
console `bond` ──┘        │                             │
                          │                             ├─ bond_api         (protocol, discovery, GadgetRegistry)
                          ├─ build_parser()              ├─ bond_coordinator (ROSTER, build_status)
                          ├─ _handlers()                 └─ bond_orchestrator (missions, MissionRunner)
                          └─ CliError → stderr, exit 1
```

The diagram shows direct call paths. The [package dependencies](../pyproject.toml)
also declare a locked local copy of `bond-utilities`, which the CLI includes
in its dependency inventory. Direct CLI source uses the imported layers
shown above. The source rule for `infrastructure.*` is checked by
[the layer-contract test](../tests/test_hardening.py).

## Modules in `src/bond_cli/`

| Module | What it computes |
|---|---|
| `__init__.py` | Package identity. Assigns `__version__` **before** importing submodules, because `manuscript_variables` reads it as the `{{PACKAGE_VERSION}}` fallback during package init. Re-exports `dispatch` and `manuscript_variables`. |
| `dispatch.py` | The whole front door: the command registries, `cmd_*` handlers, film loading, gate-manifest reconciliation, tolerant gadget harvesting, the argparse surface, and `main() -> int`. |
| `table.py` | `format_table(headers, rows) -> str` pads columns for rectangular input, using header and stringified cell widths. It joins columns with two spaces and preserves cell text. It adds no ANSI styling. |
| `manuscript_variables.py` | The `{{TOKEN}}` map: identity from `docs/manuscript/config.yaml`, fleet counts from the coordinator/orchestrator registries, surface counts from `dispatch`'s own tuples. Persists to `output/variables/manuscript_variables.json` (sorted keys). |

### `dispatch.py` in detail

**Registries used for manuscript and dependency counts.**

| Constant | Contents | Feeds |
|---|---|---|
| `COMMANDS` | declared verbs in help order | `{{COMMANDS}}`, `{{COMMAND_COUNT}}`; the parser registers help entries in `build_parser()` |
| `JSON_COMMANDS` | verbs that accept `--json` (`roster-export` is JSON by construction, so it is deliberately absent) | `{{JSON_COMMANDS}}`, `{{JSON_COMMAND_COUNT}}` |
| `DEPENDENCY_LAYERS` | the built siblings, Layer 0 → Layer 3 | `{{LAYER_NAMES}}`, `{{LAYER_COUNT}}` |
| `GADGET_FILM_SLUGS` | override hook for the whole-fleet gadget sweep (empty ⇒ roster + reference film) | fast deterministic tests |
| `BOND_ROOT` / `GATE_MANIFEST` | fleet workspace root; the aggregate gate-manifest path | `status` / `whois` / `roster-export` |

**Film loading.** `_film_package_roots(slug)` returns the candidate directories
— `<BOND_ROOT>/bond-<slug>/src` (fleet layout), `<BOND_ROOT>/<slug>/src` (bare
layout), and `<BOND_ROOT>/bond-api/films` (reference layout).
`_film_search_paths(slug)` keeps only the ones that exist, because
`bond_api.discovery` validates every path it is given. `load_film(slug)` calls
the frozen `load_provider` and converts a `DiscoveryError` into `CliError`
(exit 1).

**Gate-manifest reconciliation** — local report processing covered by the
[manifest tests](../tests/test_hardening.py):

1. `_manifest_rows()` → `{slug: row}` or `None`. An absent manifest or a failure
   to read, parse, or index its rows produces `None`. The reader indexes
   `packages` rows by their `package` field. An empty index is a valid result.
2. `_measured_coverage(row)` → `float | None`. A measured `0.0` is a real
   measurement and is preserved; a missing, non-numeric, or non-finite value
   (booleans included, since `bool` is an `int` subclass) becomes `None`.
   JSON payloads are emitted with `allow_nan=False`, so a non-finite field can
   never produce non-RFC JSON.
3. `_reconcile(record, row)` → a `replace()`d registry record whose status is
   `READY` iff `rc == 0`, else `RED`.

`_measured_roster()` composes them over the whole `ROSTER`, leaving records
untouched where the manifest has no row. `cmd_whois` reports `measured` **only**
for a film that actually has a row — a film missing from a partial manifest
reports `null`, never registry defaults dressed up as a measurement. See [local JSON reports](usage.md#local-json-reports) for
field names, registry fallback, and roster-export output behavior.

**Tolerant gadget harvest.** `register_film_gadgets(registry, slug)` imports
`<slug>.mission` using the existing provider directories. It removes the
search paths it inserted in a `finally` block. It handles the following
sources of gadget metadata.

| Convention | Handling |
|---|---|
| `register_gadgets(registry)` | called with the registry (arity from `inspect.signature`) |
| `register_gadgets()` (zero-arg) | called with no argument (arity from `inspect.signature`) |
| module `GADGETS` dict | registered directly |
| module `GADGETS` callable factory | invoked, then registered |
| module `GADGETS` = `bond_api.GadgetRegistry` | copied entry-by-entry via `lookup` |
| gadgets bound in `MissionProvider.__init__` | when `GADGETS` supplies no nonempty `gadgets_for(slug)` result, the CLI constructs the provider if a class is present and checks the module attribute again |

The CLI calls the hook first and then merges the module metadata. A later
registration for the same name in that film replaces its stored value. The
other names and the original position of the replaced name are preserved.

The hook's arity is read from its signature rather than guessed by catching a
`TypeError` on the registry call — a hook whose **body** raises `TypeError`
would otherwise be misread as a zero-arg hook and re-invoked with no argument,
escaping a misleading `TypeError: missing 1 required positional argument` and
aborting the sweep.

Import and registration errors emit a diagnostic on stderr and let a fleet
listing continue. A failed import supplies no names. A registration failure is
atomic: any entries the hook added for that slug are rolled back (restoring an
earlier snapshot if one existed) while other films' entries are untouched, and
`register_film_gadgets` returns zero. A lookup with no names reports an empty
result on stderr and returns 1. An unknown slug raises `CliError` with the same
diagnostic as `brief`.

## Relationship to the frozen `MissionProvider` contract

The [vendored bond-api protocol](../vendor/bond-api/src/bond_api/protocol.py)
defines `MissionProvider` and owns the single-provider lifecycle through
`run_mission`, which the CLI calls for `debrief`. The film packages and
bond-api's reference film implement the provider contract. Keep its stages,
fields, and interpretation of `success` consistent with that protocol. The
[usage guide](usage.md#the-missionprovider-surface-it-consumes) shows the calls
and fields used to format individual command results. The
[API reference](api/README.md#delegated-interfaces) links the vendored owners
of the interfaces. The [Bond API revision record](../vendor/bond-api/PROVENANCE.json)
identifies the source of both the protocol and the
[registry](../vendor/bond-api/src/bond_api/registry.py).
The [registration fixtures](../tests/test_deepening.py) use temporary modules
to check metadata conventions. The
[standalone verification guide](standalone.md#verify-the-package) describes
the scoped checks for this checkout. Each film package owns verification of
its provider implementation.

For `bond run`, the vendored [mission registry](../vendor/bond-orchestrator/src/bond_orchestrator/missions.py)
resolves the name and the [adapter loader](../vendor/bond-orchestrator/src/bond_orchestrator/film_providers.py)
supplies each film adapter. If that loader raises `FilmProviderError`,
the CLI asks the orchestrator for its [built-in provider](../vendor/bond-orchestrator/src/bond_orchestrator/providers.py).
The [orchestrator runner](../vendor/bond-orchestrator/src/bond_orchestrator/runner.py)
runs the mission and returns its report. The CLI prints the consolidated
report and maps the aggregate pass result to status 0 or 1. The
[orchestrator revision record](../vendor/bond-orchestrator/PROVENANCE.json) binds
these vendored modules to their source revision.

## Exit-code contract

| Code | Meaning |
|---|---|
| `0` | command succeeded |
| `1` | command failure, including a handled `CliError`, a non-passing `execute`/`debrief`/`run`, or a gadget lookup with no names |
| `2` | invalid command arguments or an unknown mission name for `bond run` |

Argparse handles help and invalid arguments before dispatch. `main()` catches
`CliError` from a handler, writes its diagnostic to stderr, and returns 1.
[`cmd_run`](../src/bond_cli/dispatch.py) handles `UnknownMissionError` itself, writes its diagnostic to
stderr, and returns 2. Other exceptions that handlers leave uncaught propagate
to the caller.

## Forbidden patterns

| Forbidden | Instead |
|---|---|
| Import `infrastructure.*` | The front door is standalone over the four layers |
| Implement mission math in `dispatch.py` | Delegate to a film's provider |
| Re-hardcode the roster | Read `bond_coordinator.registry.ROSTER` |
| Hand-author a count in prose or in `data/claim_ledger.yaml` | Derive it from a registry and expose it as a `{{TOKEN}}` |
| Emit ANSI colour | `table.format_table` — the color-safe contract |
| Mock a provider in tests | Use the SABLE reference provider or a synthetic provider in a temporary package |

## Adding a command

1. Add the verb to `build_parser()` **and** to `COMMANDS` (and to
   `JSON_COMMANDS` if it takes `--json`).
2. Add `cmd_<verb>(args) -> int` and wire it into `_handlers()`.
3. Test in-process with `dispatch.main([...])` and `capsys`. Add subprocess
   coverage for an operator-facing entry point and follow the
   [documentation update checklist](AGENTS.md#key-conventions).
4. If it introduces a countable fact, add the derivation to
   `manuscript_variables.build_tokens` and a row to `data/claim_ledger.yaml` —
   `tests/test_hardening.py` re-derives every ledger row from its named source,
   so a stale number fails the suite instead of shipping.
