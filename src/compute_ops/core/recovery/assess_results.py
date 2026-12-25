#!/usr/bin/env python3
# Define the durable outcomes of one recovery assessment; imported, never run.
"""An outcome reflects the gate that was read, never only why something failed."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, Final

if TYPE_CHECKING:
    from compute_ops.core.recovery.assess_collect import Reading
    from compute_ops.core.recovery.assess_types import Finding
    from compute_ops.core.state.recovery import Recovery

EXIT_COMPLETE: Final = 0
EXIT_REFUSED: Final = 1
EXIT_PENDING: Final = 5


class Stop(StrEnum):
    """Why an installed recovery stays active."""

    BLOCKED = "blocked"
    DECLINED = "declined"
    CHANGED = "changed"
    INTERRUPTED = "interrupted"
    FAILED = "failed"
    DISPOSAL_PENDING = "disposal_pending"
    DAMAGED = "damaged"


@dataclass(frozen=True, slots=True, kw_only=True)
class RecoveryComplete:
    """The gate of this installation is durably lifted.

    ``by_this_call`` is False when completion was only read back; nothing is
    then reported as acknowledged.
    """

    exit_status: ClassVar[int] = EXIT_COMPLETE
    installation_id: str
    acknowledged: tuple[Finding, ...]
    inspection_gap: str | None
    by_this_call: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class RecoveryPending:
    """The snapshot stays installed; ``next_step`` resumes and never reinstalls.

    Over a damaged record ``stop`` is ``Stop.DAMAGED``, and ``next_step`` and
    ``forget_commands`` are empty, as resuming would stop at the same record.
    ``recovery`` is None when the gate could not be read again, so it is not
    proven lifted.
    """

    exit_status: ClassVar[int] = EXIT_PENDING
    stop: Stop
    reason: str
    next_step: tuple[str, ...]
    recovery: Recovery | None
    blockers: tuple[Finding, ...] = ()
    findings: tuple[Finding, ...] = ()
    forget_commands: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class RecoverySuperseded:
    """Another installation replaced the one being assessed; it was left alone."""

    installation_id: str
    current: Recovery | None
    next_step: tuple[str, ...]

    @property
    def exit_status(self) -> int:
        """Stay pending only while the replacement still awaits its recovery."""
        return EXIT_PENDING if self.current is not None else EXIT_REFUSED


@dataclass(frozen=True, slots=True, kw_only=True)
class NoRecovery:
    """Nothing to resume; ``determined`` is False if state could not show that."""

    exit_status: ClassVar[int] = EXIT_REFUSED
    reason: str
    determined: bool = True


@dataclass(slots=True)
class Progress:
    """What one call established; ``committed`` follows only its own commit."""

    installation_id: str | None
    reading: Reading | None = None
    committed: tuple[Finding, ...] | None = None


type ResumeResult = RecoveryComplete | RecoveryPending | RecoverySuperseded | NoRecovery
