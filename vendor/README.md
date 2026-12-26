# Vendored BOND layers

`bond-api`, `bond-coordinator`, `bond-orchestrator` and `bond-utilities` under
this directory are byte-identical copies of the upstream layer packages (bound
by `scripts/vendor.py --check`).

Their `README.md` files are upstream copies whose relative links (for example
`docs/architecture.md`, `docs/protocol.md`, `manuscript/`, `TODO.md`) refer to
files in those sibling repositories, which are not vendored here. Repository
documentation link checks therefore exclude `vendor/`; the vendored package
source itself remains covered by the vendor provenance and contract gates.
