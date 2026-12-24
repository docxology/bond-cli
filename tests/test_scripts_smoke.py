"""Subprocess smoke tests for the thin scripts/ wrappers (real subprocess)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import PROJECT_ROOT


def _run_script(name, *args):
    return subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / name), *args],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=240,
        check=False,
    )


def test_bond_list_smoke():
    result = _run_script("bond.py", "list")
    assert result.returncode == 0, result.stderr
    lines = [ln for ln in result.stdout.splitlines() if ln.strip()]
    assert len(lines) == 27  # the full film roster


def test_bond_status_smoke():
    result = _run_script("bond.py", "status")
    assert result.returncode == 0, result.stderr
    assert "total films: 27" in result.stdout


def test_bond_missions_smoke():
    result = _run_script("bond.py", "missions")
    assert result.returncode == 0, result.stderr
    assert "OPERATION_OMNIBUS" in result.stdout


def test_bond_whois_smoke():
    result = _run_script("bond.py", "whois", "goldfinger")
    assert result.returncode == 0, result.stderr
    assert "GRAND SLAM" in result.stdout


def test_bond_roster_export_smoke():
    result = _run_script("bond.py", "roster-export")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["total"] == 27


def test_z_generate_manuscript_variables_smoke():
    result = _run_script("z_generate_manuscript_variables.py")
    assert result.returncode == 0, result.stderr
    out_path = PROJECT_ROOT / "output" / "variables" / "manuscript_variables.json"
    assert out_path.exists()
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert data["CODENAME"] == "THE FRONT DOOR"


# --------------------------------------------------------------------------- #
# V1 — byte-identical repeat runs (the determinism claim in the manuscript)
# --------------------------------------------------------------------------- #
# Two invocations against an unchanged fleet are byte-identical.  Run each in
# a fresh subprocess so a wall-clock field that *happened* to land on the same
# value within one process cannot hide; separate processes are milliseconds
# apart, so any ``generated_at: time.time()`` makes them differ.  The aggregate
# gate manifest is pinned to a temp path in each process, so ambient fleet
# state cannot move between runs.

_PINNED_MAIN = (
    "import sys\n"
    "from pathlib import Path\n"
    "from bond_cli import dispatch\n"
    "dispatch.GATE_MANIFEST = Path(sys.argv[1])\n"
    "raise SystemExit(dispatch.main(sys.argv[2:]))\n"
)


def _run_pinned_manifest(manifest: Path, *args):
    return subprocess.run(
        [sys.executable, "-c", _PINNED_MAIN, str(manifest), *args],
        cwd=PROJECT_ROOT,
        capture_output=True,
        timeout=240,
        check=False,
    )


def _write_pinned_manifest(path: Path) -> Path:
    from bond_coordinator.registry import ROSTER

    path.write_text(
        json.dumps(
            {
                "packages": [
                    {"package": r.slug, "rc": 0, "coverage": 95.0} for r in ROSTER
                ]
            }
        ),
        encoding="utf-8",
    )
    return path


def _run_two_pinned_byte_identical(manifest: Path, *args):
    first = _run_pinned_manifest(manifest, *args)
    second = _run_pinned_manifest(manifest, *args)
    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert first.stdout == second.stdout, f"{' '.join(args)} not byte-identical"
    return first


@pytest.mark.parametrize("present", [True, False])
def test_status_json_byte_identical_repeat(tmp_path, present):
    manifest = tmp_path / "gate_manifest.json"
    if present:
        _write_pinned_manifest(manifest)
    first = _run_two_pinned_byte_identical(manifest, "status", "--json")
    data = json.loads(first.stdout)
    assert data["schema_version"] == 1
    assert data["measured"] is present


@pytest.mark.parametrize("present", [True, False])
def test_roster_export_byte_identical_repeat(tmp_path, present):
    manifest = tmp_path / "gate_manifest.json"
    if present:
        _write_pinned_manifest(manifest)
    first = _run_two_pinned_byte_identical(manifest, "roster-export")
    assert json.loads(first.stdout)["total"] == 27


# --------------------------------------------------------------------------- #
# V2 — the installed ``bond`` console script is exercised (not just scripts/)
# --------------------------------------------------------------------------- #


def _run_console(*args):
    exe = Path(sys.executable)
    console = exe.with_name("bond")
    return subprocess.run(
        [str(console), *args],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=240,
        check=False,
    )


def test_console_script_matches_bootstrapper():
    """``pyproject.toml: [project.scripts] bond = \"bond_cli.dispatch:main\"``
    is a real entry point: the installed ``bond`` console script must exist and
    produce the same stdout + returncode as ``scripts/bond.py`` for the same
    argv (README: "both returning the same exit codes").
    """
    console = _run_console("list")
    assert console.returncode == 0, console.stderr
    bootstrap = _run_script("bond.py", "list")
    assert bootstrap.returncode == 0, bootstrap.stderr
    assert console.stdout == bootstrap.stdout
    assert console.returncode == bootstrap.returncode
