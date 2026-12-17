# API documentation guidance

Read the [repository rules](../../AGENTS.md) and [docs guidance](../AGENTS.md).
Use `pyproject.toml`, the parser and handler registry in
[`dispatch.py`](../../src/bond_cli/dispatch.py), and the linked vendored source
for interface claims. Check argument names, output destinations, JSON keys,
and exit cases against the implementation and [native tests](../reference/tests.md).
Keep command changes aligned with the [usage](../usage.md) and
[architecture](../architecture.md) pages. Preserve the consumed provider
contract and distinguish local helper behavior from command interfaces.
