"""The four things that can be said about a launched run, and nothing else.

Exactly four, and each kept genuinely apart from the others. The fourth ---
that what became of the run cannot currently be established --- is the one that
matters most here, because it is the one every system is tempted to round off
into something more comfortable. Folded into "still running" it invites an
endless wait; folded into "failed" it invites a second run alongside a first
that may well still be going.

So it is its own value, carrying its own explanation, and nothing anywhere in
this mechanism starts a replacement run in response to it. What to do about an
outcome nobody can establish is the operator's decision to make.
"""

from dataclasses import dataclass
from enum import StrEnum


class RunOutcome(StrEnum):
    """What is known about a run, as one of exactly four answers."""

    IN_PROGRESS = "in progress"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    UNDETERMINED = "undetermined"


@dataclass(frozen=True)
class RunReport:
    """One run's outcome, why that was concluded, and its exit status if any."""

    outcome: RunOutcome
    detail: str
    exit_status: int | None = None

    @property
    def is_undetermined(self) -> bool:
        """Return whether nothing can currently be established about this run."""
        return self.outcome is RunOutcome.UNDETERMINED


def in_progress(detail: str) -> RunReport:
    """Return the report of a run still going."""
    return RunReport(RunOutcome.IN_PROGRESS, detail)


def succeeded(detail: str) -> RunReport:
    """Return the report of a run that finished and said so."""
    return RunReport(RunOutcome.SUCCEEDED, detail, exit_status=0)


def failed(detail: str, exit_status: int | None = None) -> RunReport:
    """Return the report of a run that plainly did not finish successfully."""
    return RunReport(RunOutcome.FAILED, detail, exit_status)


def undetermined(detail: str) -> RunReport:
    """Return the report of a run whose fate cannot currently be established."""
    return RunReport(RunOutcome.UNDETERMINED, detail)
