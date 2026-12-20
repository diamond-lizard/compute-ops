"""Observe pytest collection and phases for one hybrid worker."""

from typing import TYPE_CHECKING

import pytest
from xfs_hybrid_selection import derive, validate_inventory

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

type Phases = dict[str, str]
_PASSED = {"setup": "passed", "call": "passed", "teardown": "passed"}


class Observer:
    """Seal the inventory before any case runs, then record real phase results."""

    def __init__(
        self, selectors: Sequence[str], expected: Sequence[str] | None
    ) -> None:
        """Derive from selectors when no expected IDs are given, else compare."""
        self.selectors = selectors
        self.expected = expected
        self.ids: list[str] = []
        self.phases: dict[str, Phases] = {}

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        """Remember the final collection and refuse live cases."""
        self.ids = [item.nodeid for item in session.items]
        live = next(
            (i.nodeid for i in session.items if i.get_closest_marker("live")), None
        )
        if live is not None:
            pytest.exit(f"Live case collected: {live}", returncode=2)

    def _seal(self) -> None:
        validate_inventory(self.ids)
        if self.expected is None:
            derive(self.ids, self.selectors)
        elif sorted(self.ids) != sorted(self.expected):
            message = "XFS worker collection differs from its derived IDs"
            raise ValueError(message)

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session: pytest.Session) -> None:
        """Refuse an invalid, stale, or drifted selection before fixture setup."""
        if session.testsfailed:
            return
        try:
            self._seal()
        except ValueError as error:
            pytest.exit(str(error), returncode=2)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Record every actual phase, including teardown failures."""
        phases = self.phases.setdefault(report.nodeid, {})
        if report.when in phases:
            pytest.exit(f"Duplicate phase: {report.nodeid}", returncode=2)
        status: str = report.outcome
        if hasattr(report, "wasxfail"):
            status = "xfail" if report.skipped else "xpass"
        phases[report.when] = status


def require_passed(ids: Sequence[str], phases: Mapping[str, Phases]) -> None:
    """Reject missing, extra, skipped, xfail, or failing results."""
    if set(ids) != phases.keys():
        message = "Phase results differ from the collected inventory"
        raise ValueError(message)
    if bad := [node for node in ids if phases[node] != _PASSED]:
        message = f"Not an ordinary pass in all phases: {bad[0]} {phases[bad[0]]}"
        raise ValueError(message)
