# Testing Philosophy — bond-cli (THE FRONT DOOR)

`bond-cli` is tested with **zero mocks** against **real** layers, real film
providers, real files, and real subprocesses.

## Why a CLI in particular must not be mocked

The CLI tests use in-process dispatch or a real subprocess to exercise
routing and exit statuses. The suite also tests token hydration, fixture
isolation, and vendor provenance directly.

## Zero-mock policy

Prohibited anywhere in `tests/`: `unittest.mock`, `MagicMock`, `@patch`,
`create_autospec`, or any other mocking framework.

Permitted, and used deliberately: `monkeypatch.setattr` on **this package's own
module constants** — `dispatch.BOND_ROOT`, `dispatch.GATE_MANIFEST`,
`dispatch.GADGET_FILM_SLUGS`. That is environment isolation, not dependency
replacement: it redirects real filesystem reads at real files this test wrote.
Two tests also monkeypatch a sibling layer's function to raise its **own real
exception type** (`FilmProviderError`, and a real `build_status` over a real
custom roster) to reach an error branch that cannot otherwise be provoked
locally; the objects on both sides remain real. `test_contracts.py` uses
`monkeypatch.setitem` to add a real `bond_orchestrator.protocol.Mission` to the
real `MISSIONS` registry: that is data injection into a live registry, not a
replaced dependency — the mission, the film package it names, the adapter, and
the runner are all real.

## Real substitutes for mocks

| Instead of a mock | The suite uses |
|---|---|
| a stub provider | the reference film `sable` and synthetic provider packages |
| a fake film package | a real `<slug>/src/<slug>/mission.py` written into `tmp_path` and genuinely imported |
| a fake gate manifest | a real JSON file on disk, with `GATE_MANIFEST` pointed at it |
| a patched CLI entry | `subprocess.run([sys.executable, "scripts/bond.py", ...])` |
| a fabricated coverage number | the dated measurement in `_generated/COUNTS.md`, identified as historical |

## What each test file covers

| File | Focus |
|---|---|
| `test_dispatch.py` | The command surface end-to-end: the full roster from `list`, the five protocol stages against reference and fleet fixtures, `run` over real film adapters plus the real-`FilmProviderError` fallback, `status` (plain, blocked, measured, unmeasured, malformed manifest), `gadgets` for registering and non-registering films, and every exit-code path. |
| `test_deepening.py` | The Phase-4 surface: `missions`, `whois`, `roster-export`, the `--json` variants, color-safe table behaviour, and each gadget-registration convention driven through a real tmp film package. |
| `test_contracts.py` | The two claims coverage could not see: the **exit-code** contract (a real film package whose `execute` genuinely fails, driven through `execute`, `debrief`, and a real one-package `Mission` under `run`, each paired with a passing positive control) and the **sorted-JSON-keys** contract (asserted against the raw emitted text via `object_pairs_hook`, with each handler's literal construction order pinned so the assertion cannot pass vacuously). Also the lesson-free debrief and the non-registry/non-dict `GADGETS` fall-through. |
| `test_hardening.py` | The Phase-5 edges: measured `0.0` coverage preserved, non-numeric/boolean coverage rejected, partial manifests (unmeasured films keep registry records and report `measured: null`), malformed and package-key-less manifests, the unmeasured `roster-export` branch, a film that raises on import, optional `MissionBrief` sections, the token↔registry contract, and the claim ledger re-derived from its named sources. |
| `test_manuscript_variables.py` | Token hydration: identity from config, defaults when config is absent or malformed, persistence round-trip, and a sweep asserting every `{{TOKEN}}` used in the numbered manuscript sections resolves. |
| `test_scripts_smoke.py` | The thin `scripts/` wrappers as real subprocesses, proving the operator-facing entry points work outside the pytest process. |
| [`test_vendor_provenance.py`](../tests/test_vendor_provenance.py) | Runs the vendor provenance checker as a subprocess. |

## Pin ambient state

The fleet's aggregate gate manifest lives outside this package
(`<bond root>/output/aggregate/gate_manifest.json`) and appears or disappears
as the fleet gate runs. Any test whose outcome depends on it points
`dispatch.GATE_MANIFEST` at a `tmp_path` — present for the measured branches,
deliberately absent for the unmeasured ones. Without that pin, the suite's
branch coverage moves with whoever last ran the fleet gate. This is the
package's own scar: the unmeasured `roster-export` branch went uncovered for a
whole phase purely because a manifest happened to exist in the workspace.

## Determinism

The [subprocess checks](../tests/test_scripts_smoke.py) compare the bytes
from two invocations of the status and roster-export commands using the
same inputs. A [separate status test](../tests/test_deepening.py) checks
that the response omits `generated_at`. Manifest-dependent tests isolate that file in a
temporary directory.

Python dictionaries preserve insertion order. Mapping equality ignores
order, so the [contract tests](../tests/test_contracts.py) capture the
emitted key sequence using `object_pairs_hook` and check it separately.

## Coverage is not verification

Coverage measures execution. Dedicated assertions check the returned
exit codes, emitted key order, and other interface results. The
[dated coverage archive](_generated/COUNTS.md) attributes earlier
mutation results to their historical record.

## Coverage

Use the [standalone verification commands](standalone.md#verify-the-package)
for the scoped checks. Their pytest invocation uses `--no-cov`.

In the prepared native environment, use the repository's locked
development dependencies and the Python version described by the
[installation guide](standalone.md). From the repository root, run the
full suite with branch coverage and a machine-readable report.

```sh
uv sync --locked --extra dev
uv run --no-sync pytest tests/ --cov=src --cov-branch \
  --cov-fail-under=90 --cov-report=json:coverage.json
```

The [coverage configuration](../pyproject.toml) excludes package
initializers and applies the 90% floor to one total for measured
statements and branch opportunities. The configured report measures
execution recorded by the test process.

[_generated/COUNTS.md](_generated/COUNTS.md) records a dated measurement.
Record the source revision, date, command, scope, and report when citing
a new run.
