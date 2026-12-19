"""Require every reviewed offline contract to execute and pass."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator

_PHASES = frozenset({"setup", "call", "teardown"})


@dataclass(slots=True)
class ContractEvidence:
    """Verify the reviewed module inventory and all case outcomes."""

    modules: frozenset[str]
    exact_cases: frozenset[str] = frozenset()
    expected: frozenset[str] = field(init=False, default_factory=frozenset)
    reports: dict[str, dict[str, str]] = field(init=False, default_factory=dict)
    repeated: set[str] = field(init=False, default_factory=set)

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> Iterator[None]:
        """Remember every offline case before pytest applies marker selection."""
        offline = [
            item.nodeid for item in items if item.get_closest_marker("live") is None
        ]
        self.expected = frozenset(offline)
        if len(offline) != len(self.expected):
            pytest.exit("Duplicate offline contract IDs", returncode=2)
        yield

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session: pytest.Session) -> None:
        """Reject missing modules or deselected cases before executing anything."""
        if session.testsfailed:
            return
        actual = [item.nodeid for item in session.items]
        if len(actual) != len(self.expected) or set(actual) != self.expected:
            pytest.exit(
                "Contract selection differs from the offline inventory", returncode=2
            )
        modules = {node.partition("::")[0] for node in self.expected}
        if missing := self.modules - modules:
            detail = ", ".join(sorted(missing))
            pytest.exit(f"Contract module coverage mismatch: {detail}", returncode=2)
        additions = {
            node
            for node in self.expected
            if node.partition("::")[0] not in self.modules
        }
        if additions != self.exact_cases:
            detail = ", ".join(sorted(additions ^ self.exact_cases))
            pytest.exit(f"Exact XFS contract coverage mismatch: {detail}", returncode=2)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Record actual phase results rather than pytest's exit code alone."""
        phases = self.reports.setdefault(report.nodeid, {})
        if report.when in phases:
            self.repeated.add(report.nodeid)
        phases[report.when] = (
            "xfail/xpass" if hasattr(report, "wasxfail") else report.outcome
        )

    def gaps(self) -> dict[str, str]:
        """Explain failures, skips, missing phases, and unexpected results."""
        gaps = dict.fromkeys(self.expected - self.reports.keys(), "not exercised")
        gaps.update(
            dict.fromkeys(self.reports.keys() - self.expected, "unexpected result")
        )
        gaps.update(
            (node, str(phases))
            for node, phases in self.reports.items()
            if node in self.expected and not _passed(phases)
        )
        gaps.update(dict.fromkeys(self.repeated, "duplicate phase result"))
        return gaps


def _passed(phases: dict[str, str]) -> bool:
    return phases.keys() == _PHASES and set(phases.values()) == {"passed"}
