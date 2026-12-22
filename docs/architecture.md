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
| `dispatch.py` | The whole front door: the command registries, twelve `cmd_*` handlers, film loading, gate-manifest reconciliation, tolerant gadget harvesting, the argparse surface, and `main() -> int`. |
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

**Film loading.** `_film_search_paths(slug)` returns only *existing* directories
— `<BOND_ROOT>/<slug>/src` (fleet layout) and `<BOND_ROOT>/bond-api/films`
(reference layout) — because `bond_api.discovery` validates every path it is
given. `load_film(slug)` calls the frozen `load_provider` and converts a
`DiscoveryError` into `CliError` (exit 1).

**Gate-manifest reconciliation** — local report processing covered by the
[manifest tests](../tests/test_hardening.py):

1. `_manifest_rows()` → `{slug: row}` or `None`. An absent manifest or a failure
   to read, parse, or index its rows produces `None`. The reader indexes
   `packages` rows by their `package` field. An empty index is a valid result.
2. `_measured_coverage(row)` → `float | None`. A measured `0.0` is a real
   measurement and is preserved; only a missing or non-numeric value (booleans
   included, since `bool` is an `int` subclass) becomes `None`.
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
listing continue. A failed import supplies no names. A registration failure
returns zero from `register_film_gadgets` and leaves any metadata already
registered in place. `cmd_gadgets` reads the registry after the call, so it
can still print those names on stdout and return success. A lookup with no
names reports an empty result on stderr and returns 1. An unknown slug raises
`CliError` with the same diagnostic as `brief`.

## Relationship to the frozen `MissionProvider` contract

**bond-cli ships no `mission.py` and implements no `MissionProvider`.** It is
the fleet's pure *consumer* of that protocol; the providers live in the film
packages and in bond-api's reference film. The front door touches the frozen
surface at exactly these points:

| Command | Frozen surface used |
|---|---|
| `brief` | `provider.brief() -> MissionBrief` (`film`, `codename`, `objectives`, optional `assets`/`constraints`) |
| `recon` | `provider.recon(ReconRequest(goal=...)) -> ReconReport` (`findings`) |
| `plan` | `provider.plan(brief) -> MissionPlan` (`steps`) |
| `execute` | `provider.execute(plan) -> MissionOutcome` (`success`, `results`, `provenance`) |
| `debrief` | `bond_api.protocol.run_mission(provider, request) -> Debrief` (all five stages) |
| `gadgets` | `bond_api.registry.GadgetRegistry` (`register`, `lookup`, `gadgets_for`, `films`) |

Because the CLI reads only these fields, a film package may deepen its internals
freely and the front door needs no change. Conversely, **the front door must
never add a stage, rename a field, or reinterpret `success`** — that would fork
the protocol for the whole fleet.

`bond run` is the one command that does not touch a provider directly: it
resolves a mission from `bond_orchestrator.missions`, binds each package id to
its real film adapter via `film_providers.load_film_providers`, falls back to
the orchestrator's built-in deterministic provider on `FilmProviderError`,
and hands the whole set to `MissionRunner`.

## Exit-code contract

| Code | Meaning |
|---|---|
| `0` | command succeeded |
| `1` | command failure — unknown/malformed film (`CliError`), a non-passing `execute`/`debrief`/`run`, an empty gadget lookup |
| `2` | argparse misuse, and an unknown mission name for `bond run` |

`main()` catches only `CliError`; anything else is a genuine bug and propagates
with a traceback rather than being swallowed into a misleading exit code.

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
