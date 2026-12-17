# bond-cli API

## Command and data contracts

The installed `bond` command and `python scripts/bond.py` both call
[`bond_cli.dispatch.main`](../../src/bond_cli/dispatch.py). The
[command reference](../usage.md#commands) lists each command, its arguments,
and the layer it calls. The [architecture guide](../architecture.md#exit-code-contract)
describes exit codes and error handling. This distribution exposes a terminal
entry point and importable Python modules.

| Machine-readable command | Record shape |
| --- | --- |
| `bond list --json` | Array in roster order. Each row has `rank`, `slug`, `film`, `year`, and `codename`. |
| `bond missions --json` | Array in `MISSION_NAMES` order with `name`, `packages`, and `chain` per mission. Use `packages` for its ordered package IDs. |
| `bond status --json` | Object with `manifest` (`bond-cli-status`), `schema_version`, `total`, `counts_by_status`, `coverage`, `blocked`, and `measured`. Coverage includes `known`, `unknown`, `mean`, `minimum`, `maximum`, and `at_or_above_90`. Each blocked row has `slug` and `reason`. |
| `bond whois <film> --json` | Registry fields `slug`, `rank`, `film`, `year`, `codename`, `status`, `coverage`, and `concepts`, plus `built` and `measured`. `built` checks for a provider file. `measured` is `{status, coverage}` when the manifest contains a matching row and `null` otherwise. |
| `bond roster-export [--output PATH]` | Object with `manifest` (`bond-cli-roster-export`), `schema_version`, `total`, and `packages`. Each row has `rank`, `slug`, `film`, `year`, `codename`, `status`, `coverage`, and `concepts`. Without `--output`, writes JSON to stdout. With `--output`, creates missing parent directories, replaces the target with UTF-8 JSON, and prints its path. |

Both `schema_version` fields are currently `1`. Object keys are sorted.
Only films with matching manifest rows are overlaid in `status` and
`roster-export`. `status.measured` means the manifest supplied a usable row
mapping, which may be empty or partial. `whois` keeps registry and measured
values separate. A measured coverage of `0.0` is retained and a missing or
non-numeric measurement is `null` in a reconciled row. Without a readable,
parseable row mapping, these commands fall back to registry data.

## Python entry points and local helpers

The package namespace re-exports `dispatch` and `manuscript_variables`.
Handlers and helpers are source-level interfaces for this checkout. Use the
listed command interface for shell integrations.

| Source | Interface |
| --- | --- |
| [`dispatch.py`](../../src/bond_cli/dispatch.py) | `main(argv=None)` accepts CLI arguments without the program name and reads process argv when omitted. It writes to stdout/stderr and returns the handler's integer code. Argparse help or invalid arguments can raise `SystemExit`. `build_parser()` constructs the parser. `COMMANDS`, `JSON_COMMANDS`, and `DEPENDENCY_LAYERS` drive the documented registries. |
| [`dispatch.py`](../../src/bond_cli/dispatch.py) | `load_film(slug)` loads a provider through `bond_api.discovery.load_provider` using this checkout's fleet/reference layout. It converts `DiscoveryError` to `CliError`. `register_film_gadgets(registry, slug)` imports the film module and adds gadget registrations to the supplied registry. A failed import or registration reports a diagnostic and returns zero. |
| [`table.py`](../../src/bond_cli/table.py) | `format_table(headers, rows)` returns deterministic space-padded text for aligned headers and rows. Pass the expected number of cells in each row. An empty header returns an empty string and empty rows return the header line. |
| [`manuscript_variables.py`](../../src/bond_cli/manuscript_variables.py) | `read_identity(root)` and `read_paper_version(root)` read config identity with package defaults. `build_tokens(root)` returns a string map derived from configuration and package registries. `generate_variables(root, *, require_analysis_outputs=False)` returns that map and writes `output/variables/manuscript_variables.json`. Its compatibility flag does not gate generation. `load_generated(root)` loads the persisted map, or returns an empty mapping when the file is absent or cannot be read or parsed. |

## Delegated interfaces

- [bond-api protocol](../../vendor/bond-api/src/bond_api/protocol.py),
  [discovery](../../vendor/bond-api/src/bond_api/discovery.py), and
  [gadget registry](../../vendor/bond-api/src/bond_api/registry.py) own
  the provider contract. The [usage guide](../usage.md#the-missionprovider-surface-it-consumes)
  lists the provider call sequence and fields consumed by the front door.
- [bond-coordinator registry](../../vendor/bond-coordinator/src/bond_coordinator/registry.py)
  supplies the roster and [status aggregation](../../vendor/bond-coordinator/src/bond_coordinator/status.py)
  combines the registry rows passed by the CLI.
- [bond-orchestrator missions](../../vendor/bond-orchestrator/src/bond_orchestrator/missions.py),
  [film adapters](../../vendor/bond-orchestrator/src/bond_orchestrator/film_providers.py), and
  [runner](../../vendor/bond-orchestrator/src/bond_orchestrator/runner.py) own the canned
  mission lifecycle. The CLI falls back to a built-in provider when an adapter
  raises `FilmProviderError`.
- [bond-utilities](../../vendor/bond-utilities/README.md) is a vendored
  dependency used by film providers. The command registry delegates the front
  door's verbs to the protocol, coordinator, and orchestrator layers.

For maintainer script entry points, see the [script reference](../reference/scripts.md).
