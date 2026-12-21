#!/usr/bin/env python3
# Ask each separate question; only a literal true consents. Holds no lock.
"""Known blockers are refused before this runs, so no answer here can waive one."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_prompts import (
    AccountPrompt,
    ProgressPrompt,
    RestorePrompt,
    UncertaintyPrompt,
)
from compute_ops.core.recovery.install_results import Declined
from compute_ops.core.recovery.install_stop import StoppedError

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_disclosure import InstallPreview
    from compute_ops.core.recovery.install_ports import InstallPorts
    from compute_ops.core.recovery.preflight_comparison import Comparison


@dataclass(frozen=True, slots=True, kw_only=True)
class Consents:
    """What was acknowledged and when each acknowledgement was given."""

    uncertain: bool
    account_at: int | None
    progress_at: int | None


def _require(decision: Decision, *, answer: bool | None) -> None:
    if answer is not True:
        raise StoppedError(Declined(decision=decision))


def ask(preview: InstallPreview, found: Comparison, ports: InstallPorts) -> Consents:
    """Put only the questions this restoration raises, then the final one."""
    confirm, now = ports.confirm, ports.clock
    account_at = progress_at = None
    if found.needs_inspection_ack:
        answer = confirm.uncertainty(UncertaintyPrompt(preview=preview))
        _require(Decision.UNCERTAINTY, answer=answer)
    if found.needs_account_consent:
        answer = confirm.account_change(AccountPrompt(preview=preview))
        _require(Decision.ACCOUNT_CHANGE, answer=answer)
        account_at = now()
    if found.needs_progress_ack:
        answer = confirm.progress_loss(ProgressPrompt(preview=preview))
        _require(Decision.PROGRESS_LOSS, answer=answer)
        progress_at = now()
    _require(Decision.RESTORE, answer=confirm.restore(RestorePrompt(preview=preview)))
    return Consents(
        uncertain=found.needs_inspection_ack,
        account_at=account_at,
        progress_at=progress_at,
    )
