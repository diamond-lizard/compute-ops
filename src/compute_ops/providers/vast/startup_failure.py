#!/usr/bin/env python3
# Imported by the startup waits: judge whether Vast says that a startup has failed.
"""A fatal status ends a startup at once, an error message only if it lasts."""

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from compute_ops.core.last_report import LastReport
from compute_ops.core.startup_errors import InstanceStartupFailedError
from compute_ops.providers.vast.instance_states import RUNNING

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.readiness_deadlines import Deadline
    from compute_ops.providers.base.identity import ResourceId

FATAL_STATES: Final = frozenset({"error", "exited", "failed", "offline", "unknown"})
# How long error messages may be seen before they end a startup.
ERROR_GRACE_SECONDS: Final = 30.0
_ERROR_WORD: Final = re.compile(r"\berror\b", re.IGNORECASE)


@dataclass(slots=True)
class StartupJudge:
    """What one instance's reads have said about its startup.

    Only a read which shows the instance is given to it.
    """

    instance: ResourceId
    since: float | None = None
    held: tuple[str, str] | None = None
    last: LastReport = field(default_factory=LastReport)

    def hold(self, status: str, message: str) -> None:
        """Keep a read's report until its wait knows that the reply is not late."""
        self.held = (status, message)

    def rule(self, clock: Callable[[], float]) -> None:
        """Judge the held report, if the latest look left one."""
        held, self.held = self.held, None
        if held is not None:
            self.judge(clock(), *held)

    def judge_unless_late(self, stage: Deadline, status: str, message: str) -> None:
        """Judge a report which arrived now, unless ``stage`` has run out."""
        if not stage.expired():
            self.judge(stage.clock(), status, message)

    def judge(self, now: float, status: str, message: str) -> None:
        """Raise ``InstanceStartupFailedError`` if the startup has failed.

        A fatal status raises at once. Otherwise error messages must have been
        seen for ``ERROR_GRACE_SECONDS``; a read without one, or with a running
        instance, starts that time again.
        """
        self.last = LastReport(status, message)
        word = status.lower()
        if word in FATAL_STATES:
            raise InstanceStartupFailedError(self.instance, status, message)
        if word == RUNNING or _ERROR_WORD.search(message) is None:
            self.since = None
            return
        if self.since is None:
            self.since = now
        if now - self.since >= ERROR_GRACE_SECONDS:
            raise InstanceStartupFailedError(self.instance, status, message)


@dataclass(slots=True)
class StartupJudges:
    """One judge per instance, kept from its endpoint wait into its SSH wait."""

    held: dict[ResourceId, StartupJudge] = field(default_factory=dict)

    def of(self, instance: ResourceId) -> StartupJudge:
        """Return this instance's judge, a new one the first time."""
        return self.held.setdefault(instance, StartupJudge(instance))
