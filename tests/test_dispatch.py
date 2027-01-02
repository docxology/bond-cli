"""In-process tests for bond_cli.dispatch — real delegation, zero mocks."""

from __future__ import annotations

import json

import pytest

from bond_cli import dispatch


def _run(capsys, argv):
    code = dispatch.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


# --------------------------------------------------------------------------- #
# list / status (registry + coordinator, no film imports)
# --------------------------------------------------------------------------- #


def test_list_returns_all_films(capsys):
    code, out, _ = _run(capsys, ["list"])
    assert code == 0
    lines = [ln for ln in out.splitlines() if ln.strip()]
    assert len(lines) == 27
    assert any("goldfinger" in ln and "GRAND SLAM" in ln for ln in lines)
    assert lines[0].startswith(" 1")


def test_status_snapshot(capsys):
    code, out, _ = _run(capsys, ["status"])
    assert code == 0
    assert "suite status" in out
    assert "total films: 27" in out
    assert "coverage:" in out


def test_status_blocked(capsys, monkeypatch):
    """A RED package surfaces as blocked (real build_status over a custom roster)."""
    from dataclasses import replace

    import bond_coordinator.status as st
    from bond_coordinator.registry import get_package
    from bond_coordinator.types import PackageStatus

    red = replace(get_package("goldfinger"), status=PackageStatus.RED)
    real_build = st.build_status
    monkeypatch.setattr(st, "build_status", lambda **kw: real_build(roster=(red,)))
    code, out, _ = _run(capsys, ["status"])
    assert code == 0
    assert "blocked:" in out
    assert "goldfinger" in out


# --------------------------------------------------------------------------- #
# protocol lifecycle — reference film (sable, numpy-free)
# --------------------------------------------------------------------------- #


def test_brief_sable(capsys):
    code, out, _ = _run(capsys, ["brief", "sable"])
    assert code == 0
    assert "film: sable" in out
    assert "codename: THE PROTOCOL" in out
    assert "objectives:" in out


def test_recon_sable(capsys):
    code, out, _ = _run(capsys, ["recon", "sable"])
    assert code == 0
    assert out.strip()  # findings printed


def test_recon_sable_with_goal(capsys):
    code, out, _ = _run(capsys, ["recon", "sable", "prove the contract"])
    assert code == 0
    assert "prove the contract" in out


def test_plan_sable(capsys):
    code, out, _ = _run(capsys, ["plan", "sable"])
    assert code == 0
    assert "execute" in out


def test_execute_sable(capsys):
    code, out, _ = _run(capsys, ["execute", "sable"])
    assert code == 0
    assert "success: True" in out
    assert "provenance:" in out


def test_debrief_sable(capsys):
    code, out, _ = _run(capsys, ["debrief", "sable"])
    assert code == 0
    assert "success: True" in out
    assert "film: sable" in out


# --------------------------------------------------------------------------- #
# real film package path (a real temporary MissionProvider)
# --------------------------------------------------------------------------- #


def test_debrief_real_tmp_film(capsys, monkeypatch, tmp_path):
    from conftest import write_film

    write_film(
        tmp_path,
        "tst_fleetfilm",
        "from bond_api.protocol import MissionBrief, MissionOutcome, MissionPlan, "
        "Provenance, Debrief, ReconReport, Finding, Step\n"
        "class MissionProvider:\n"
        "    film = 'tst_fleetfilm'\n"
        "    def brief(self):\n"
        "        return MissionBrief(film=self.film, codename='GRAND SLAM', "
        "objectives=('hold the line',))\n"
        "    def recon(self, request):\n"
        "        return ReconReport(findings=(Finding(label='goal', "
        "detail=request.goal),))\n"
        "    def plan(self, brief):\n"
        "        return MissionPlan(steps=(Step(name='act', action='run'),))\n"
        "    def execute(self, plan):\n"
        "        return MissionOutcome(success=True, results={'ok': True}, "
        "provenance=Provenance(package_version='0.1.0', seed=1, "
        "input_hash='tmp'))\n"
        "    def debrief(self, outcome):\n"
        "        return Debrief(outcome=outcome)\n",
    )
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    code, out, _ = _run(capsys, ["debrief", "tst_fleetfilm"])
    assert code == 0
    assert "film: tst_fleetfilm" in out
    assert "success: True" in out
    assert "GRAND SLAM" in out


def test_bond_prefixed_fleet_layout_all_stages(capsys, monkeypatch, tmp_path):
    """A film in the fleet's ``bond-<slug>/src/<slug>`` layout loads for every
    protocol stage and for gadget discovery."""
    from conftest import write_film

    write_film(
        tmp_path,
        "tst_prefixed",
        "GADGETS = {'widget': 'gadget'}\n"
        "from bond_api.protocol import MissionBrief, MissionOutcome, MissionPlan, "
        "Provenance, Debrief, ReconReport, Finding, Step\n"
        "class MissionProvider:\n"
        "    film = 'tst_prefixed'\n"
        "    def brief(self):\n"
        "        return MissionBrief(film=self.film, codename='FLEET', "
        "objectives=('hold the line',))\n"
        "    def recon(self, request):\n"
        "        return ReconReport(findings=(Finding(label='goal', "
        "detail=request.goal),))\n"
        "    def plan(self, brief):\n"
        "        return MissionPlan(steps=(Step(name='act', action='run'),))\n"
        "    def execute(self, plan):\n"
        "        return MissionOutcome(success=True, results={'ok': True}, "
        "provenance=Provenance(package_version='0.1.0', seed=1, "
        "input_hash='tmp'))\n"
        "    def debrief(self, outcome):\n"
        "        return Debrief(outcome=outcome)\n",
        repo="bond-tst_prefixed",
    )
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)

    for argv in (
        ["brief", "tst_prefixed"],
        ["recon", "tst_prefixed"],
        ["plan", "tst_prefixed"],
        ["execute", "tst_prefixed"],
        ["debrief", "tst_prefixed"],
    ):
        code, out, _ = _run(capsys, argv)
        assert code == 0, (argv, out)
        assert out.strip()

    code, out, _ = _run(capsys, ["gadgets", "tst_prefixed"])
    assert code == 0
    assert "widget" in out

    monkeypatch.setattr(dispatch, "GADGET_FILM_SLUGS", ("tst_prefixed",))
    code, out, _ = _run(capsys, ["gadgets"])
    assert code == 0
    assert "tst_prefixed" in out


def test_run_singlet(capsys):
    code, out, _ = _run(capsys, ["run", "OPERATION_SINGLET"])
    assert code == 0
    assert "consolidated debrief" in out
    assert "goldfinger" in out


def test_run_fallback_to_builtin(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    code, out, _ = _run(capsys, ["run", "OPERATION_SINGLET"])
    assert code == 0
    assert "consolidated debrief" in out
    assert "goldfinger" in out


def test_run_reports_broken_film_provider(capsys, monkeypatch, tmp_path):
    from conftest import write_film

    write_film(tmp_path, "goldfinger", "GADGETS = {}\n")
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    code, out, err = _run(capsys, ["run", "OPERATION_SINGLET"])
    assert code == 2
    assert not out
    assert "cannot discover film 'goldfinger'" in err


# --------------------------------------------------------------------------- #
# gadgets
# --------------------------------------------------------------------------- #


def test_gadgets_film_real(capsys, monkeypatch, tmp_path):
    from conftest import write_film

    write_film(tmp_path, "tst_gadgetfilm", "GADGETS = {'g1': 'one'}\n")
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    code, out, _ = _run(capsys, ["gadgets", "tst_gadgetfilm"])
    assert code == 0
    assert out.strip()  # the film registers a gadget


def test_gadgets_film_none(capsys):
    # sable (reference) registers no gadgets -> empty lookup, exit 1.
    # The failure text goes to STDERR (C2): stdout must be empty.
    code, out, err = _run(capsys, ["gadgets", "sable"])
    assert code == 1
    assert "no gadgets registered for film 'sable'" in err
    assert out == ""


def test_gadgets_unknown_film_cli_error(capsys):
    # C1: an unknown slug raises a CliError (stderr, exit 1), same "not
    # available" wording as brief/plan — not the generic empty-lookup message.
    code, out, err = _run(capsys, ["gadgets", "definitely_not_a_film"])
    assert code == 1
    assert "film 'definitely_not_a_film' is not available" in err
    assert "no gadgets registered" not in err
    assert out == ""


def test_gadgets_all_films(capsys, monkeypatch, tmp_path):
    from conftest import write_film

    write_film(tmp_path, "tst_one", "GADGETS = {'one': 'first'}\n")
    write_film(tmp_path, "tst_two", "GADGETS = {'two': 'second'}\n")
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    monkeypatch.setattr(dispatch, "GADGET_FILM_SLUGS", ("tst_one", "tst_two"))
    code, out, _ = _run(capsys, ["gadgets"])
    assert code == 0
    assert "tst_one" in out
    assert "tst_two" in out


def test_gadgets_empty_registry(capsys, monkeypatch):
    monkeypatch.setattr(dispatch, "GADGET_FILM_SLUGS", ("sable",))  # registers nothing
    code, out, err = _run(capsys, ["gadgets"])
    assert code == 1
    assert "no film gadgets registered in the fleet" in err
    assert out == ""


def test_default_gadget_slugs():
    slugs = dispatch._default_gadget_slugs()
    assert len(slugs) == 28  # 27 roster films + the reference film
    assert slugs[-1] == "sable"


def test_register_gadgets_no_module(tmp_path):
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    assert dispatch.register_film_gadgets(registry, "no_such_film_zzz") == 0
    assert registry.films() == ()


def test_register_gadgets_hook_body_typeerror_is_contained(
    tmp_path, monkeypatch, capsys
):
    """Regression (defect A): a one-arg ``register_gadgets(registry)`` whose
    BODY raises ``TypeError`` must not be misread as a zero-arg hook and
    re-invoked with no argument.

    The old ``except TypeError: register()`` fallback turned a real defect in a
    film's hook body into a SECOND, misleading ``TypeError: missing 1 required
    positional argument`` that escaped the sweep.  Now the arity is read from
    the signature, so the body's own ``TypeError`` surfaces as a diagnostic and
    the film contributes 0 instead of aborting the fleet sweep.
    """
    pkg_dir = tmp_path / "tst_typerr" / "src" / "tst_typerr"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "mission.py").write_text(
        "def register_gadgets(registry):\n    raise TypeError('boom: inside the hook body')\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    added = dispatch.register_film_gadgets(registry, "tst_typerr")
    err = capsys.readouterr().err
    assert added == 0
    assert "boom: inside the hook body" in err  # the REAL error, diagnosed
    assert "missing 1 required positional" not in err  # not the misleading one
    assert registry.films() == ()


def test_register_gadgets_hook_body_error_is_contained(tmp_path, monkeypatch):
    """Sweep resilience: a film whose ``register_gadgets(registry)`` body raises
    any exception contributes 0 and does not abort the whole-fleet sweep."""
    pkg_dir = tmp_path / "tst_hookboom" / "src" / "tst_hookboom"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "mission.py").write_text(
        "def register_gadgets(registry):\n    raise RuntimeError('Q-branch fire')\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    assert dispatch.register_film_gadgets(registry, "tst_hookboom") == 0
    assert registry.films() == ()


def _write_partial_film(root, slug):
    pkg_dir = root / slug / "src" / slug
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "mission.py").write_text(
        "def register_gadgets(registry):\n"
        f"    registry.register({slug!r}, {{'leaked': 'partial gadget'}})\n"
        "    raise RuntimeError('boom: after registering')\n",
        encoding="utf-8",
    )
    return pkg_dir


def test_register_gadgets_partial_registration_is_rolled_back(
    tmp_path, monkeypatch, capsys
):
    """A hook that registers a gadget and THEN raises must leave no entry for
    that film, while unrelated films stay registered."""
    healthy = tmp_path / "tst_healthy" / "src" / "tst_healthy"
    healthy.mkdir(parents=True)
    (healthy / "__init__.py").write_text("", encoding="utf-8")
    (healthy / "mission.py").write_text(
        "GADGETS = {'healthy': 'unrelated film gadget'}\n", encoding="utf-8"
    )
    _write_partial_film(tmp_path, "tst_partial")
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)

    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    assert dispatch.register_film_gadgets(registry, "tst_healthy") == 1
    assert dispatch.register_film_gadgets(registry, "tst_partial") == 0
    err = capsys.readouterr().err
    assert "boom: after registering" in err
    assert registry.gadgets_for("tst_partial") == ()
    assert "tst_partial" not in registry.films()
    assert registry.gadgets_for("tst_healthy") == ("healthy",)

    code, out, err = _run(capsys, ["gadgets", "tst_partial"])
    assert code == 1
    assert out == ""
    assert "failed to register" in err


def test_register_gadgets_partial_registration_restores_snapshot(tmp_path, monkeypatch):
    """An earlier registration for the same slug survives a later failed hook."""
    _write_partial_film(tmp_path, "tst_partial")
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    registry.register("tst_partial", {"prior": "existing gadget"})
    assert dispatch.register_film_gadgets(registry, "tst_partial") == 0
    assert registry.gadgets_for("tst_partial") == ("prior",)


def test_register_gadgets_zero_arg_hook_via_signature(tmp_path, monkeypatch):
    """A genuinely zero-arg ``register_gadgets()`` hook is still called (arity
    read from signature, not guessed by catching TypeError)."""
    pkg_dir = tmp_path / "tst_zeroarg" / "src" / "tst_zeroarg"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "mission.py").write_text(
        "GADGETS: dict[str, str] = {}\n"
        "def register_gadgets() -> None:\n"
        "    GADGETS['sigzero'] = 'zero-arg via signature'\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    assert dispatch.register_film_gadgets(registry, "tst_zeroarg") == 1
    assert registry.gadgets_for("tst_zeroarg") == ("sigzero",)


def test_register_gadgets_uninspectable_hook(tmp_path, monkeypatch, capsys):
    """Regression: a film whose ``register_gadgets`` is a callable that cannot be
    introspected (an invalid ``__signature__`` makes ``inspect.signature``
    raise) must not crash discovery — it degrades to a diagnostic and 0."""
    pkg_dir = tmp_path / "tst_unintp" / "src" / "tst_unintp"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "mission.py").write_text(
        "def register_gadgets(registry):\n"
        "    raise RuntimeError('should not be reached')\n"
        "register_gadgets.__signature__ = 'not-a-signature'\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    # Uninspectable -> falls back to calling with the registry; if that then
    # raises, the whole call is contained (diagnostic, 0), never a traceback.
    added = dispatch.register_film_gadgets(registry, "tst_unintp")
    err = capsys.readouterr().err
    assert added == 0
    assert "tst_unintp" in err
    assert registry.films() == ()


def test_status_human_none_coverage_does_not_print_none(capsys, monkeypatch, tmp_path):
    """Regression (defect E): with no manifest, the human status previously
    printed ``min=None% max=None%``.  Both must render ``N/A`` like the mean."""
    monkeypatch.setattr(dispatch, "GATE_MANIFEST", tmp_path / "absent.json")
    code, out, _ = _run(capsys, ["status"])
    assert code == 0
    assert "min=N/A" in out
    assert "max=N/A" in out
    assert "None%" not in out


def test_register_gadgets_module_without_hook():
    from bond_api.registry import GadgetRegistry

    registry = GadgetRegistry()
    assert dispatch.register_film_gadgets(registry, "sable") == 0  # no hook
    assert registry.films() == ()


def test_register_gadgets_real(monkeypatch, tmp_path):
    from bond_api.registry import GadgetRegistry
    from conftest import write_film

    write_film(tmp_path, "tst_realgad", "GADGETS = {'real': 'gadget'}\n")
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)
    registry = GadgetRegistry()
    added = dispatch.register_film_gadgets(registry, "tst_realgad")
    assert added > 0
    assert registry.gadgets_for("tst_realgad")


def test_register_gadgets_provider_bound_construction(capsys, monkeypatch, tmp_path):
    """A film that binds gadgets in ``MissionProvider.__init__`` (empty
    ``GADGETS`` at import) is constructed and then harvested."""
    from bond_api.registry import GadgetRegistry
    from conftest import write_film

    write_film(
        tmp_path,
        "tst_provbound",
        "from bond_api.registry import GadgetRegistry\n"
        "GADGETS = GadgetRegistry()\n"
        "class MissionProvider:\n"
        "    def __init__(self):\n"
        "        GADGETS.register('tst_provbound', "
        "{'market_corner': 'market', 'laser_threat': 'laser'})\n",
    )
    monkeypatch.setattr(dispatch, "BOND_ROOT", tmp_path)

    registry = GadgetRegistry()
    added = dispatch.register_film_gadgets(registry, "tst_provbound")
    assert added > 0
    names = registry.gadgets_for("tst_provbound")
    assert "market_corner" in names

    # And the CLI surfaces them.
    code, out, _ = _run(capsys, ["gadgets", "tst_provbound"])
    assert code == 0
    assert "market_corner" in out and "laser_threat" in out


def test_status_measured_from_gate_manifest(capsys, monkeypatch, tmp_path):
    """bond status reflects REAL measured fleet state when the gate manifest exists."""
    from bond_coordinator.registry import ROSTER

    manifest = tmp_path / "gate_manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "packages": [
                    {
                        "package": r.slug,
                        "rc": 0,
                        "passed": 1,
                        "coverage": round(95 + (i % 5), 1),
                    }
                    for i, r in enumerate(ROSTER)
                ]
            }
        )
    )
    monkeypatch.setattr(dispatch, "GATE_MANIFEST", manifest)

    code, out, _ = _run(capsys, ["status"])
    assert code == 0
    assert "ready: 27" in out
    assert "measured)" in out
    # Coverage is computed from the reconciled roster, never N/A now.
    assert "mean=" in out and "N/A" not in out


def test_status_falls_back_without_manifest(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(dispatch, "GATE_MANIFEST", tmp_path / "absent.json")
    code, out, _ = _run(capsys, ["status"])
    assert code == 0
    assert "total films: 27" in out
    assert "scaffolded: 27" in out
    assert "mean=N/A" in out


def test_status_malformed_manifest_falls_back(capsys, monkeypatch, tmp_path):
    bad = tmp_path / "gate_manifest.json"
    bad.write_text("not json")
    monkeypatch.setattr(dispatch, "GATE_MANIFEST", bad)
    code, out, _ = _run(capsys, ["status"])
    assert code == 0
    assert "total films: 27" in out


# --------------------------------------------------------------------------- #
# failure / exit-code paths
# --------------------------------------------------------------------------- #


def test_unknown_film_exit_1(capsys):
    code, _, err = _run(capsys, ["brief", "definitely_not_a_film"])
    assert code == 1
    assert "not available" in err


def test_unknown_mission_exit_2(capsys):
    code, _, err = _run(capsys, ["run", "OPERATION_NOT_REAL"])
    assert code == 2
    assert "unknown mission" in err


def test_unknown_subcommand():
    with pytest.raises(SystemExit) as exc:
        dispatch.main(["frobnicate"])
    assert exc.value.code == 2


def test_missing_film_argument():
    with pytest.raises(SystemExit) as exc:
        dispatch.main(["brief"])
    assert exc.value.code == 2


def test_fmt_value_json():
    assert dispatch._fmt_value({"a": 1}) == '{"a": 1}'
    assert dispatch._fmt_value(3) == "3"
