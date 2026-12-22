# Reproducibility

{{PACKAGE_NAME}} derives package and fleet surface counts from the
configured sources. The token producer prefers
`docs/manuscript/config.yaml` and probes `manuscript/config.yaml` if the
first path is absent. It uses the package defaults for unavailable or
invalid identity and version fields. Counts come from the CLI declarations,
coordinator roster, and orchestrator mission registry. The claim ledger
records the symbols behind those counts, and the ledger test compares the
stored values with the same sources.

## Inputs and repeatability

Status reconciliation reads the aggregate manifest at
`output/aggregate/gate_manifest.json` under the fleet root, which may be
outside the package checkout. With the file absent, the command reports
the registry view. The reader indexes the manifest's `packages` rows by
their `package` field. Matching rows update the registry view. Registry
entries without matching rows retain their original records. The reported
status can therefore change when the manifest changes. Branch-specific
in-process tests point the manifest at temporary files or absent paths.

The subprocess smoke tests run from the project root. They compare
`status --json` and `roster-export` output bytes across unchanged inputs at
that location, including any manifest visible to those subprocesses.
A separate status test checks the absence of `generated_at`. The
installed console entry point and the script bootstrap are compared
for stdout and exit status on the same `list` invocation. These
assertions establish repeatability for the exercised fixtures.

## Verification

Use the [scoped package checks](https://github.com/docxology/bond-cli/blob/04976d1e9a7e77ebfb7aa3070e83cfed3ce063d7/docs/standalone.md#verify-the-package)
for manuscript, manifest, subprocess and vendoring verification. From
the checkout, generate the token artifact with the locked environment.

```sh
uv sync --locked --extra dev
uv run --no-sync python scripts/z_generate_manuscript_variables.py
```

The producer writes `output/variables/manuscript_variables.json`.
The pinned renderer resolves the numbered source sections into
`output/manuscript/`. Its validation uses the evaluation plan and
committed source for provenance, with reports under `output/reports/`.
The [testing guide](https://github.com/docxology/bond-cli/blob/04976d1e9a7e77ebfb7aa3070e83cfed3ce063d7/docs/testing_philosophy.md#coverage)
documents the separate coverage-enabled run and the provenance to retain.
The [rendering guide](https://github.com/docxology/bond-cli/blob/04976d1e9a7e77ebfb7aa3070e83cfed3ce063d7/docs/rendering.md)
defines the pinned Template reader procedure.
