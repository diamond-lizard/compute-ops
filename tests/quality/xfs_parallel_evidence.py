"""Check real pytest collection and distinguish passes from unexercised cases."""

from typing import TYPE_CHECKING

import pytest
from xfs_parallel_plan import SEEDS

if TYPE_CHECKING:
    from xfs_parallel_plan import Inventory

type Phases = dict[str, str]


class Evidence:
    """Observe collection and reports independently of terminal output."""

    def __init__(self, expected: list[str] | None = None) -> None:
        """Require a plan before a worker can execute cases."""
        self.expected = expected
        self.inventory: Inventory = {}
        self.phases: dict[str, Phases] = {}

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        """Record the final offline inventory and session-fixture consumers."""
        for item in session.items:
            _offline(item, self.inventory)
            fixtures = item.fixturenames if isinstance(item, pytest.Function) else ()
            self.inventory[item.nodeid] = sorted(SEEDS.intersection(fixtures))

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session: pytest.Session) -> None:
        """Refuse selection drift before fixture setup."""
        if session.config.option.collectonly or session.testsfailed:
            return
        if self.expected is None or list(self.inventory) != self.expected:
            pytest.exit("XFS worker collection differs from its plan", returncode=2)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Record every actual phase, including teardown failures."""
        phases = self.phases.setdefault(report.nodeid, {})
        if report.when in phases:
            pytest.exit(f"Duplicate phase: {report.nodeid}", returncode=2)
        status: str = report.outcome
        if hasattr(report, "wasxfail"):
            status = "xfail" if report.skipped else "xpass"
        phases[report.when] = status


def _offline(item: pytest.Item, inventory: Inventory) -> None:
    if item.nodeid in inventory or item.get_closest_marker("live"):
        pytest.exit(f"Invalid offline collection: {item.nodeid}", returncode=2)


def outcome(phases: Phases) -> str:
    """Classify only complete normal, skipped, or expected-failure results."""
    setup, call, end = (phases.get(phase) for phase in ("setup", "call", "teardown"))
    if end == "passed" and setup in ("skipped", "xfail") and call is None:
        return setup
    if end == "passed" and setup == "passed" and call in ("passed", "skipped", "xfail"):
        return call
    message = f"Incomplete or failing result: {phases}"
    raise ValueError(message)


def summarize(expected: list[str], phases: dict[str, Phases]) -> dict[str, int]:
    """Reject missing, extra, or nonpassing results; count skips separately."""
    if not expected or set(expected) != phases.keys():
        message = "XFS worker results differ from the planned inventory"
        raise ValueError(message)
    totals = dict.fromkeys(("passed", "skipped", "xfail"), 0)
    for result in phases.values():
        totals[outcome(result)] += 1
    return totals
