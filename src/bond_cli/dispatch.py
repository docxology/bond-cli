"""bond-cli — THE FRONT DOOR: unified terminal CLI for the PROJECT BOND suite.

Thin dispatch over the fleet's built layers. All business logic lives in the
sibling packages; this module only routes arguments, loads providers with the
FROZEN bond-api contract, formats output, and maps outcomes to exit codes.

Commands (verb-first; the film/argument comes after the verb)::

    bond list                     the film roster (coordinator registry)
    bond brief <film>             a film's MissionBrief
    bond recon <film> [goal]      a film's ReconReport
    bond plan <film>              a film's MissionPlan
    bond execute <film>           execute a film's plan -> MissionOutcome
    bond debrief <film>           full five-stage flow -> Debrief
    bond run <mission>            run a canned orchestrator mission
    bond status                   suite status snapshot (coordinator)
    bond gadgets [film]           gadget registry lookup (bond-api)
    bond missions                 canned orchestrator missions
    bond whois <film>             registry + measured identity of a film
    bond roster-export            fleet roster as JSON (--output writes a file)

``list``, ``status``, ``missions``, ``whois``, ``gadgets`` and ``run`` accept
``--json`` for machine-readable output; ``roster-export`` is JSON by
construction. Human
tables are rendered color-safe by :mod:`bond_cli.table` (fixed-width
alignment, never ANSI).

Exit codes: ``0`` on success, ``1`` on a command failure (unknown film, a
non-passing execute/debrief, failed run), ``2`` on argparse misuse.

Determinism: film providers are fixed-seed/deterministic, output ordering is
canonical (roster order, sorted result keys), and no command writes wall-clock
data anywhere.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import math
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from .table import format_table

#: Mission codename of this package.
CLI_CODENAME = "THE FRONT DOOR"

#: Human-readable suite name.
SUITE_NAME = "PROJECT BOND"

#: Default recon goal when ``bond recon <film>`` is given no explicit goal.
DEFAULT_RECON_GOAL = "general reconnaissance"

#: Suite root: the parent of every package dir, and the fleet workspace root.
BOND_ROOT = Path(__file__).resolve().parents[3]

#: Aggregate gate manifest (written by the fleet gate runner): slug -> measured
#: gate result.  ``bond status`` reads this so the front door reflects REAL
#: measured fleet state (coverage + readiness), not a pre-mission ledger.
GATE_MANIFEST = BOND_ROOT / "output" / "aggregate" / "gate_manifest.json"

#: The ordered command registry (drives help + manuscript COMMANDS token).
COMMANDS: tuple[str, ...] = (
    "list",
    "brief",
    "recon",
    "plan",
    "execute",
    "debrief",
    "run",
    "status",
    "gadgets",
    "missions",
    "whois",
    "roster-export",
)

#: Commands that accept ``--json`` for machine-readable output. ``roster-export``
#: is deliberately absent: it is JSON by construction and takes no flag.
JSON_COMMANDS: tuple[str, ...] = (
    "list",
    "status",
    "missions",
    "whois",
    "gadgets",
    "run",
)

#: The built sibling layers this front door delegates to, in dependency order
#: (Layer 0 → Layer 3). The front door itself is Layer 4 and owns no mission
#: logic; this tuple is the single source of the manuscript LAYER_* tokens.
DEPENDENCY_LAYERS: tuple[str, ...] = (
    "bond-utilities",
    "bond-api",
    "bond-coordinator",
    "bond-orchestrator",
)


class CliError(Exception):
    """A command-level failure the CLI turns into exit code 1."""


# --------------------------------------------------------------------------- #
# Film discovery
# --------------------------------------------------------------------------- #


def _film_package_roots(slug: str) -> tuple[Path, ...]:
    """Candidate package roots for ``slug`` (the search paths, existing or not).

    Fleet film repositories are named ``bond-<slug>`` while their Python package
    keeps the bare slug under ``src/``. A bare ``<slug>`` directory is still
    accepted for a checkout that stages the package without the repository
    prefix, and ``bond-api/films`` is the reference layout.
    """
    return (
        BOND_ROOT / f"bond-{slug}" / "src",
        BOND_ROOT / slug / "src",
        BOND_ROOT / "bond-api" / "films",
    )


def _film_search_paths(slug: str) -> list[str]:
    """Existing search paths for a film provider: the fleet dirs, then bond-api's
    films. ``bond_api`` validates that every provided path is a directory, so
    missing candidates (e.g. ``sable`` living only under ``bond-api/films``)
    are filtered out here."""
    return [str(path) for path in _film_package_roots(slug) if path.is_dir()]


def load_film(slug: str) -> Any:
    """Load a film's :class:`~bond_api.protocol.MissionProvider` (real).

    Uses the FROZEN bond-api discovery contract; raises :class:`CliError`
    (exit 1) when the film is missing or malformed.
    """
    from bond_api.discovery import DiscoveryError, load_provider

    try:
        return load_provider(slug, search_paths=_film_search_paths(slug))
    except DiscoveryError as exc:
        raise CliError(f"film {slug!r} is not available: {exc}") from exc


# --------------------------------------------------------------------------- #
# Output formatting (deterministic)
# --------------------------------------------------------------------------- #


def _fmt_brief(brief: Any) -> str:
    lines = [f"film: {brief.film}", f"codename: {brief.codename}", "objectives:"]
    lines.extend(f"  - {obj}" for obj in brief.objectives)
    if brief.assets:
        lines.append("assets:")
        lines.extend(f"  - {asset.kind}: {asset.name}" for asset in brief.assets)
    if brief.constraints:
        lines.append("constraints:")
        lines.extend(f"  - {c.kind}: {c.detail}".rstrip(":") for c in brief.constraints)
    return "\n".join(lines)


def _fmt_value(value: Any) -> str:
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, sort_keys=True, default=str, allow_nan=False)
    return str(value)


def _dump_json(payload: Any) -> str:
    """Render a CLI JSON payload strictly (RFC 8259: never emit NaN/Infinity)."""
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False)


# --------------------------------------------------------------------------- #
# Command handlers (uniform ``(args) -> int`` signature)
# --------------------------------------------------------------------------- #


def cmd_list(args: argparse.Namespace) -> int:
    """``bond list [--json]`` — the coordinator film roster."""
    from bond_coordinator.registry import ROSTER

    if args.json:
        print(
            _dump_json(
                [
                    {
                        "rank": rec.rank,
                        "slug": rec.slug,
                        "film": rec.film,
                        "year": rec.year,
                        "codename": rec.codename,
                    }
                    for rec in ROSTER
                ]
            )
        )
        return 0
    for rec in ROSTER:
        print(f"{rec.rank:>2}  {rec.slug:<28} {rec.film} ({rec.year})  {rec.codename}")
    return 0


def cmd_brief(args: argparse.Namespace) -> int:
    """``bond brief <film>`` — print a film's MissionBrief."""
    provider = load_film(args.film)
    print(_fmt_brief(provider.brief()))
    return 0


def cmd_recon(args: argparse.Namespace) -> int:
    """``bond recon <film> [goal]`` — print a film's ReconReport findings."""
    from bond_api.protocol import ReconRequest

    provider = load_film(args.film)
    report = provider.recon(ReconRequest(goal=args.goal or DEFAULT_RECON_GOAL))
    for finding in report.findings:
        print(f"- {finding.label}: {finding.detail}".rstrip(":"))
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    """``bond plan <film>`` — print a film's MissionPlan steps."""
    provider = load_film(args.film)
    plan = provider.plan(provider.brief())
    for step in plan.steps:
        print(f"- {step.name} [{step.action}]")
    return 0


def cmd_execute(args: argparse.Namespace) -> int:
    """``bond execute <film>`` — execute a film's plan and print the outcome."""
    provider = load_film(args.film)
    outcome = provider.execute(provider.plan(provider.brief()))
    print(f"success: {outcome.success}")
    for key in sorted(outcome.results):
        print(f"  {key}: {_fmt_value(outcome.results[key])}")
    provenance = outcome.provenance
    print(
        f"provenance: package={provenance.package_version} seed={provenance.seed} "
        f"input_hash={provenance.input_hash}"
    )
    return 0 if outcome.success else 1


def cmd_debrief(args: argparse.Namespace) -> int:
    """``bond debrief <film>`` — run the full five-stage flow, print the debrief."""
    from bond_api.protocol import ReconRequest, run_mission

    provider = load_film(args.film)
    debrief = run_mission(provider, ReconRequest(goal=DEFAULT_RECON_GOAL))
    outcome = debrief.outcome
    print(f"film: {provider.film}")
    print(f"brief codename: {provider.brief().codename}")
    print(f"success: {outcome.success}")
    if debrief.lessons:
        for lesson in debrief.lessons:
            print(f"- {lesson}")
    return 0 if outcome.success else 1


def cmd_run(args: argparse.Namespace) -> int:
    """``bond run <mission>`` — execute a canned orchestrator mission end-to-end.

    Uses the real film providers when a film package is built on disk; falls
    back to the orchestrator's built-in deterministic provider otherwise.
    """
    from bond_orchestrator.film_providers import FilmProviderError
    from bond_orchestrator.missions import UnknownMissionError, get_mission
    from bond_orchestrator.runner import MissionRunner

    try:
        mission = get_mission(args.mission)
    except UnknownMissionError as exc:
        print(f"bond: {exc}", file=sys.stderr)
        return 2

    try:
        providers: dict[str, Any] = {
            package_id: _resolve_provider(package_id)
            for package_id in mission.package_ids()
        }
    except FilmProviderError as exc:
        print(f"bond: {exc}", file=sys.stderr)
        return 2

    report = MissionRunner(providers).run(mission)
    if args.json:
        payload = {
            "mission": report.mission.name,
            "order": list(report.order),
            "all_verdicts_pass": report.all_verdicts_pass(),
            "verdicts": {item.package_id: item.verdict for item in report.debriefs},
            "debriefs": [item.as_dict() for item in report.debriefs],
            "executions": [item.as_dict() for item in report.executions],
        }
        print(_dump_json(payload))
    else:
        print(report.consolidated_debrief())
    return 0 if report.all_verdicts_pass() else 1


def _resolve_provider(package_id: str) -> Any:
    """Bind ``package_id`` to its real film adapter, or the orchestrator's
    built-in deterministic provider when the film is not built on disk."""
    from bond_orchestrator.film_providers import film_package_dir, load_film_providers
    from bond_orchestrator.providers import get_provider

    checkout = film_package_dir(BOND_ROOT, package_id)
    if not (checkout / "src" / package_id / "mission.py").is_file():
        return get_provider(package_id)
    return load_film_providers((package_id,), BOND_ROOT)[package_id]


def _measured_coverage(row: dict[str, Any]) -> float | None:
    """Extract a measured coverage % from a gate-manifest row.

    Returns ``None`` only when the row carries no usable number — a measured
    ``0.0`` is a real measurement (a package whose suite covered nothing) and
    must NOT be laundered into "unknown".
    """
    value = row.get("coverage")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _manifest_rows() -> dict[str, dict[str, Any]] | None:
    """Gate-manifest rows keyed by package slug.

    Returns ``None`` when the manifest is absent, unreadable, or malformed —
    the honest "no measurement available" signal. Never raises: a broken
    manifest degrades the front door to registry-only reporting, it does not
    fail a command.
    """
    if not GATE_MANIFEST.is_file():
        return None
    try:
        manifest = json.loads(GATE_MANIFEST.read_text())
        return {row["package"]: row for row in manifest.get("packages", [])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _reconcile(record: Any, row: dict[str, Any]) -> Any:
    """Overlay one measured gate row onto its registry record.

    ``rc == 0`` is the only pass condition (``ready``); anything else is
    ``red``. Coverage comes from :func:`_measured_coverage`.
    """
    from dataclasses import replace

    from bond_coordinator.types import PackageStatus

    status = PackageStatus.READY if row.get("rc") == 0 else PackageStatus.RED
    return replace(record, status=status, coverage=_measured_coverage(row))


def _measured_roster() -> tuple[Any, ...] | None:
    """Return the roster reconciled against the aggregate gate manifest.

    Each film with a measured gate row gets its REAL status and measured
    coverage %.  A roster film with no row keeps its registry record unchanged
    (the manifest may cover only part of the fleet).  Returns ``None`` when no
    manifest is available.
    """
    rows = _manifest_rows()
    if rows is None:
        return None
    from bond_coordinator.registry import ROSTER

    return tuple(
        _reconcile(record, rows[record.slug]) if record.slug in rows else record
        for record in ROSTER
    )


def cmd_status(args: argparse.Namespace) -> int:
    """``bond status [--json]`` — suite-status snapshot (measured when known)."""
    from bond_coordinator.status import build_status

    roster = _measured_roster()
    status = build_status(roster=roster) if roster is not None else build_status()
    if args.json:
        print(
            _dump_json(
                {
                    "manifest": "bond-cli-status",
                    "schema_version": 1,
                    "total": status.total,
                    "counts_by_status": {
                        state.value: count
                        for state, count in status.counts_by_status.items()
                    },
                    "coverage": {
                        "known": status.coverage.known,
                        "unknown": status.coverage.unknown,
                        "mean": status.coverage.mean,
                        "minimum": status.coverage.minimum,
                        "maximum": status.coverage.maximum,
                        "at_or_above_90": status.coverage.at_or_above_floor,
                    },
                    "blocked": [
                        {"slug": blocked.slug, "reason": blocked.reason}
                        for blocked in status.blocked_packages
                    ],
                    "measured": roster is not None,
                }
            )
        )
        return 0
    print(f"{SUITE_NAME} suite status ({CLI_CODENAME})")
    print(f"total films: {status.total}")
    for state, count in status.counts_by_status.items():
        print(f"  {state.value}: {count}")
    coverage = status.coverage
    mean = f"{coverage.mean:.1f}%" if coverage.mean is not None else "N/A"
    minimum = f"{coverage.minimum:.1f}%" if coverage.minimum is not None else "N/A"
    maximum = f"{coverage.maximum:.1f}%" if coverage.maximum is not None else "N/A"
    print(
        f"coverage: mean={mean} min={minimum} max={maximum} "
        f"at_or_above_90={coverage.at_or_above_floor} ({coverage.known} measured)"
    )
    if status.blocked_packages:
        print("blocked:")
        for blocked in status.blocked_packages:
            print(f"  - {blocked.slug}: {blocked.reason}")
    return 0


def cmd_missions(args: argparse.Namespace) -> int:
    """``bond missions [--json]`` — the orchestrator's canned missions."""
    from bond_orchestrator.missions import MISSION_NAMES, MISSIONS

    if args.json:
        print(
            _dump_json(
                [
                    {
                        "name": name,
                        "packages": list(MISSIONS[name].package_ids()),
                        "chain": " → ".join(MISSIONS[name].package_ids()),
                    }
                    for name in MISSION_NAMES
                ]
            )
        )
        return 0
    print(
        format_table(
            ["MISSION", "PACKAGES"],
            [
                [name, " → ".join(MISSIONS[name].package_ids())]
                for name in MISSION_NAMES
            ],
        )
    )
    return 0


def _film_built(slug: str) -> bool:
    """Whether the film's provider module exists on disk (fleet or reference)."""
    return any(
        (root / slug / "mission.py").is_file() for root in _film_package_roots(slug)
    )


def cmd_whois(args: argparse.Namespace) -> int:
    """``bond whois <film> [--json]`` — registry + measured identity of a film."""
    from bond_coordinator.registry import get_package

    try:
        record = get_package(args.film)
    except KeyError as exc:
        raise CliError(f"no registry record for film {args.film!r}: {exc}") from exc

    # ``measured`` is populated ONLY when the gate manifest actually carries a
    # row for this film. A film absent from a partial manifest reports
    # ``null`` — never the registry defaults dressed up as a measurement.
    measured: dict[str, Any] | None = None
    rows = _manifest_rows()
    row = rows.get(args.film) if rows is not None else None
    if row is not None:
        reconciled = _reconcile(record, row)
        measured = {
            "status": reconciled.status.value,
            "coverage": reconciled.coverage,
        }

    payload = {
        "slug": record.slug,
        "rank": record.rank,
        "film": record.film,
        "year": record.year,
        "codename": record.codename,
        "status": record.status.value,
        "coverage": record.coverage,
        "concepts": list(record.concepts),
        "built": _film_built(record.slug),
        "measured": measured,
    }
    if args.json:
        print(_dump_json(payload))
        return 0

    print(
        format_table(
            ["FIELD", "VALUE"], [[key, value] for key, value in payload.items()]
        )
    )
    return 0


def _roster_payload(roster: tuple[Any, ...]) -> list[dict[str, Any]]:
    """JSON-safe roster rows (used by ``roster-export``)."""
    return [
        {
            "rank": record.rank,
            "slug": record.slug,
            "film": record.film,
            "year": record.year,
            "codename": record.codename,
            "status": record.status.value,
            "coverage": record.coverage,
            "concepts": list(record.concepts),
        }
        for record in roster
    ]


def cmd_roster_export(args: argparse.Namespace) -> int:
    """``bond roster-export [--output PATH]`` — the fleet roster as JSON.

    Exports the reconciled roster (measured status/coverage from the gate
    manifest) when the manifest exists, else the plain registry. JSON is
    key-sorted and deterministic.
    """
    roster = _measured_roster()
    if roster is None:
        from bond_coordinator.registry import ROSTER

        roster = ROSTER
    payload = _dump_json(
        {
            "manifest": "bond-cli-roster-export",
            "schema_version": 1,
            "total": len(roster),
            "packages": _roster_payload(roster),
        }
    )
    if args.output:
        target = Path(args.output)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(payload + "\n", encoding="utf-8")
        except OSError as exc:
            raise CliError(f"cannot write roster export to {target}: {exc}") from exc
        print(target)
        return 0
    print(payload)
    return 0


def _invoke_register_hook(register: Callable[..., Any], registry: Any) -> None:
    """Call a film's ``register_gadgets`` hook with the arity it actually accepts.

    The fleet uses three hook shapes: ``register_gadgets(registry)``,
    ``register_gadgets(registry=None)``, and ``register_gadgets()``.  The arity
    is read from the signature so that a ``TypeError`` raised *inside* a
    one-argument hook body is never misread as a "zero-arg hook" and re-invoked
    with no arguments — which previously leaked a second, misleading
    ``TypeError: missing 1 required positional argument`` up through the whole
    sweep and masked the film's real defect.
    """
    try:
        params: Any = inspect.signature(register).parameters.values()
    except (TypeError, ValueError):  # uninspectable callable (e.g. a builtin)
        params = ()
    accepts_arg = any(
        p.kind
        in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        or p.kind is inspect.Parameter.VAR_POSITIONAL
        for p in params
    )
    if accepts_arg:
        register(registry)
    else:
        register()


def _rollback_gadgets(registry: Any, slug: str, snapshot: dict[str, Any]) -> None:
    """Restore ``slug``'s registry entries after a partially failed registration.

    A film's hook may register gadgets and then raise; leaving those entries in
    a shared registry would make the broken film look healthy. Other films'
    entries are untouched.
    """
    if registry.gadgets_for(slug):
        registry.drop_film(slug)
    if snapshot:
        registry.register(slug, snapshot)


def register_film_gadgets(registry: Any, slug: str) -> int:
    """Import ``slug``'s mission module and register its gadgets (real discovery).

    Tolerates every fleet convention: a ``register_gadgets(registry)`` hook or
    a zero-arg ``register_gadgets()`` hook, a module-level ``GADGETS`` registry
    (bond-api GadgetRegistry / plain dict / callable factory), and gadgets
    bound only when ``MissionProvider()`` is constructed.  A film with nothing
    to offer, or one that fails to import, contributes 0 (bulk gadget
    discovery never crashes the CLI).

    Returns the number of gadgets newly registered.
    """
    inserted = [entry for entry in _film_search_paths(slug) if entry not in sys.path]
    for entry in inserted:
        sys.path.insert(0, entry)
    try:
        try:
            module = importlib.import_module(f"{slug}.mission")
        except Exception as exc:
            print(
                f"bond: gadget discovery: import of {slug!r} failed: {exc}",
                file=sys.stderr,
            )
            return 0
        before = {
            name: registry.lookup(slug, name) for name in registry.gadgets_for(slug)
        }

        try:
            # 1) the register_gadgets hook exists in either arity.
            register = getattr(module, "register_gadgets", None)
            if callable(register):
                _invoke_register_hook(register, registry)

            # 2) merge the module-level GADGETS source regardless of hook style.
            gadgets = getattr(module, "GADGETS", None)
            provider_cls = getattr(module, "MissionProvider", None)
            if callable(gadgets) and not hasattr(gadgets, "items"):
                gadgets = gadgets()  # callable factory returning the registry
            shelf_empty = (
                not (hasattr(gadgets, "gadgets_for") and gadgets.gadgets_for(slug))
                if gadgets is not None
                else True
            )
            if shelf_empty and isinstance(provider_cls, type):
                provider_cls()  # provider-bound convention registers at construction
                gadgets = getattr(module, "GADGETS", None) or gadgets
            if gadgets is not None:
                if callable(gadgets) and not hasattr(gadgets, "items"):
                    gadgets = gadgets()  # callable factory returning the registry
                if hasattr(gadgets, "gadgets_for") and hasattr(gadgets, "lookup"):
                    registry.register(
                        slug,
                        {
                            name: gadgets.lookup(slug, name)
                            for name in gadgets.gadgets_for(slug)
                        },
                    )
                elif isinstance(gadgets, dict):
                    registry.register(slug, gadgets)
        except Exception as exc:
            _rollback_gadgets(registry, slug, before)
            print(
                f"bond: gadget discovery: {slug!r} failed to register: {exc}",
                file=sys.stderr,
            )
            return 0
        return len(registry.gadgets_for(slug)) - len(before)
    finally:
        for entry in inserted:
            sys.path.remove(entry)  # we inserted each; guaranteed present


#: Films scanned by ``bond gadgets`` with no argument (default: the whole roster
#: plus the reference film). Overridable for fast/deterministic tests.
GADGET_FILM_SLUGS: tuple[str, ...] = ()


def _default_gadget_slugs() -> tuple[str, ...]:
    from bond_coordinator.registry import ROSTER

    return (*tuple(rec.slug for rec in ROSTER), "sable")


def cmd_gadgets(args: argparse.Namespace) -> int:
    """``bond gadgets [film]`` — GadgetRegistry lookup."""
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    if args.film:
        # C1: an unknown film is a CliError (same "not available" wording as
        # brief/plan); a *built* film whose mission import fails is diagnosed
        # to stderr by register_film_gadgets while still contributing 0.
        if not _film_built(args.film):
            raise CliError(f"film {args.film!r} is not available")
        register_film_gadgets(registry, args.film)
        names = registry.gadgets_for(args.film)
        if not names:
            # C2: failure text belongs on stderr, never on stdout.
            print(f"no gadgets registered for film {args.film!r}", file=sys.stderr)
            return 1
        if args.json:
            print(_dump_json({"film": args.film, "gadgets": list(names)}))
        else:
            for name in names:
                print(name)
        return 0

    for slug in GADGET_FILM_SLUGS or _default_gadget_slugs():
        register_film_gadgets(registry, slug)

    if not registry.films():
        # C2: failure text belongs on stderr, never on stdout.
        print("no film gadgets registered in the fleet", file=sys.stderr)
        return 1
    if args.json:
        print(
            _dump_json(
                {
                    "gadgets": {
                        film: list(registry.gadgets_for(film))
                        for film in sorted(registry.films())
                    }
                }
            )
        )
        return 0
    for film in registry.films():
        names = registry.gadgets_for(film)
        print(f"{film:<28} {', '.join(names)}")
    return 0


# --------------------------------------------------------------------------- #
# arg-parsing + dispatch
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    """Build the argv surface (thin: argument shaping only)."""
    from bond_coordinator.registry import ROSTER

    parser = argparse.ArgumentParser(
        prog="bond",
        description=f"{SUITE_NAME} front door ({CLI_CODENAME}) — film "
        "brief/recon/plan/execute/debrief, orchestrator missions, suite status, gadgets.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    list_parser = sub.add_parser(
        "list", help=f"list all {len(ROSTER)} films from the registry"
    )
    list_parser.add_argument("--json", action="store_true", help="emit JSON rows")

    for verb in ("brief", "recon", "plan", "execute", "debrief"):
        p = sub.add_parser(verb, help=f"{verb} a film's protocol stage")
        p.add_argument("film")
        if verb == "recon":
            p.add_argument("goal", nargs="?", default=None)

    run = sub.add_parser("run", help="run a canned orchestrator mission")
    run.add_argument("mission")
    run.add_argument("--json", action="store_true", help="emit JSON payload")

    status_parser = sub.add_parser("status", help="suite status snapshot")
    status_parser.add_argument("--json", action="store_true", help="emit JSON snapshot")

    gadgets = sub.add_parser("gadgets", help="gadget registry lookup")
    gadgets.add_argument("film", nargs="?", default=None)
    gadgets.add_argument("--json", action="store_true", help="emit JSON payload")

    missions = sub.add_parser("missions", help="list canned orchestrator missions")
    missions.add_argument("--json", action="store_true", help="emit JSON rows")

    whois = sub.add_parser("whois", help="registry + measured identity of a film")
    whois.add_argument("film")
    whois.add_argument("--json", action="store_true", help="emit JSON payload")

    export = sub.add_parser("roster-export", help="fleet roster as JSON")
    export.add_argument(
        "--output", default=None, help="write JSON to PATH instead of stdout"
    )

    return parser


def _handlers() -> dict[str, Callable[[argparse.Namespace], int]]:
    return {
        "list": cmd_list,
        "brief": cmd_brief,
        "recon": cmd_recon,
        "plan": cmd_plan,
        "execute": cmd_execute,
        "debrief": cmd_debrief,
        "run": cmd_run,
        "status": cmd_status,
        "gadgets": cmd_gadgets,
        "missions": cmd_missions,
        "whois": cmd_whois,
        "roster-export": cmd_roster_export,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point (console script ``bond`` + ``scripts/bond.py``)."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _handlers()[args.command](args)
    except CliError as exc:
        print(f"bond: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
