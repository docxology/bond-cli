# Install and verify bond-cli

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run
from the project root:

```sh
uv sync --locked
uv run --no-sync bond list
uv run --no-sync bond status --json
```

`uv sync --locked` installs the four Bond layers from `vendor/`, along with
the direct NumPy and PyYAML dependencies from the lockfile.
The package supports Python 3.11 or later. The checkout selects Python 3.15.
The full native test run requires Python 3.14 or later for generated
provider annotations.

## Reference provider

The SABLE fixture in [bond-api](https://github.com/docxology/bond-api) is a
deterministic protocol contract demonstration. It can be placed at
`../bond-api/films/sable/mission.py` relative to the bond-cli checkout.
With SABLE present, `uv run --no-sync bond brief sable` prints the
reference provider's description.

Without an aggregate gate manifest, the status commands show registry
declarations and missing measured values. The tests for measured status
use temporary manifests.

## Verify the package

The test suite is self-contained: it writes real temporary film packages
(including the `sable` reference provider) under `tmp_path` and pins
`dispatch.BOND_ROOT` there, so no sibling fleet checkout is required.

```sh
uv sync --locked --extra dev
uv run --no-sync pytest --cov=src --cov-fail-under=90 tests/
uv run --no-sync ruff check src/ scripts/ tests/
uv run --no-sync ruff format --check src/ scripts/ tests/
uv run --no-sync mypy src/ scripts/
uv run --no-sync python scripts/vendor.py --check
```

The scoped subset described below also passes with coverage disabled:

```sh
uv run --no-sync pytest --no-cov tests/test_manuscript_variables.py tests/test_hardening.py \
  tests/test_scripts_smoke.py tests/test_vendor_provenance.py
```

See [the coverage archive](_generated/COUNTS.md) and the
[testing philosophy](testing_philosophy.md). The
[rendering guide](rendering.md) describes the separate paper build.
