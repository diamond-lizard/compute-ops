#!/usr/bin/env python3
# Distinguish not installed, installed and pending, and complete; never run.
"""An uncertain publication stays its own result, never read as not installed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_results import EXIT_REFUSED

if TYPE_CHECKING:
    from compute_ops.core.recovery.assess_results import ResumeResult
    from compute_ops.core.recovery.install_published import (
        Installed,
        InstalledDisposalPending,
        PublicationUncertain,
    )
    from compute_ops.core.recovery.install_results import (
        Changed,
        Declined,
        IncomingMismatch,
        IncomingUnverified,
        Refused,
    )


@dataclass(frozen=True, slots=True)
class Restored:
    """The snapshot was installed; ``recovery`` says where its gate stands."""

    install: Installed | InstalledDisposalPending
    recovery: ResumeResult


type RestoreResult = (
    Refused
    | Declined
    | Changed
    | IncomingUnverified
    | IncomingMismatch
    | PublicationUncertain
    | Restored
)


def exit_status(result: RestoreResult) -> int:
    """Without a proven installation every result is a failure."""
    if isinstance(result, Restored):
        return result.recovery.exit_status
    return EXIT_REFUSED
