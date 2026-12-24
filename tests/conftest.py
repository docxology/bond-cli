"""Shared pytest helpers — zero mocks, real providers + real subprocess.

The front door is tested in-process (``bond_cli.dispatch.main``) against REAL
film providers (a generated light reference film for the protocol lifecycle,
real temporary film packages for gadgets/missions), plus a subprocess smoke
layer for the ``scripts/bond.py`` entry point. No sibling fleet checkout is
required: film packages are written to a session temp root and ``BOND_ROOT``
is pinned there by an autouse fixture.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]

_REFERENCE_FILM = '''"""A minimal deterministic reference MissionProvider for the test suite."""

from __future__ import annotations

from bond_api.protocol import (
    Debrief,
    Finding,
    MissionBrief,
    MissionOutcome,
    MissionPlan,
    Provenance,
    ReconReport,
    ReconRequest,
    Step,
)

__all__ = ["MissionProvider"]


class MissionProvider:
    film = "sable"

    def brief(self) -> MissionBrief:
        return MissionBrief(
            film=self.film,
            codename="THE PROTOCOL",
            objectives=("verify the frozen contract", "exercise every stage"),
        )

    def recon(self, request: ReconRequest) -> ReconReport:
        return ReconReport(
            findings=(Finding(label="goal", detail=request.goal),)
        )

    def plan(self, brief: MissionBrief) -> MissionPlan:
        return MissionPlan(
            steps=(
                Step(name="contract", action="load_manifest"),
                Step(name="execute", action="run_mission_flow"),
                Step(name="verify", action="check_outcome"),
            )
        )

    def execute(self, plan: MissionPlan) -> MissionOutcome:
        return MissionOutcome(
            success=True,
            results={"steps_completed": len(plan.steps)},
            provenance=Provenance(
                package_version="0.1.0",
                seed=7,
                input_hash="sable-reference-input",
            ),
        )

    def debrief(self, outcome: MissionOutcome) -> Debrief:
        return Debrief(outcome=outcome, lessons=("deterministic provenance",))
'''


def write_film(
    root: pathlib.Path, slug: str, source: str, *, repo: str | None = None
) -> pathlib.Path:
    """Write a real importable film package at ``root/<repo>/src/<slug>/``.

    ``repo`` defaults to the slug (bare layout); pass ``f"bond-{slug}"`` for
    the fleet repository layout.
    """
    pkg_dir = root / (repo or slug) / "src" / slug
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "mission.py").write_text(source, encoding="utf-8")
    return pkg_dir


@pytest.fixture(scope="session")
def film_root(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    root = tmp_path_factory.mktemp("films")
    write_film(root, "sable", _REFERENCE_FILM)
    return root


@pytest.fixture(autouse=True)
def _pin_film_root(monkeypatch: pytest.MonkeyPatch, film_root: pathlib.Path) -> None:
    """Isolate film discovery from any ambient fleet checkout."""
    from bond_cli import dispatch

    monkeypatch.setattr(dispatch, "BOND_ROOT", film_root)
