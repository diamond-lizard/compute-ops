#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_run to describe what --from did.
"""Never call an uncertain or installed outcome unchanged."""

from typing import TYPE_CHECKING

from compute_ops.api_outcomes import (
    Changed,
    Declined,
    IncomingMismatch,
    IncomingUnverified,
    Installed,
    PublicationUncertain,
    Refused,
)
from compute_ops.cli.restore_blocker_text import blocker_lines
from compute_ops.cli.restore_recovery_text import recovery_lines
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.verified_account import UNPROVEN_KEY

if TYPE_CHECKING:
    from compute_ops.api_outcomes import (
        InstalledDisposalPending,
        RestoreResult,
    )


def _installed(found: Installed | InstalledDisposalPending) -> list[str]:
    staged = found.staged
    lines = [f"Backup installed (snapshot {found.receipt.snapshot_id})."]
    lines += [
        f"Warning: host-key pin in slot {slot} was not restored: {reason}"
        for slot, reason in staged.pins
    ]
    lines += [
        f"Warning: the backup recorded a pin discrepancy in slot {item.slot}: "
        f"{item.kind}"
        for item in staged.discrepancies
    ]
    if not isinstance(found, Installed):
        lines.append(f"The superseded tree at {found.stage} was not removed.")
    return lines


def _refused(found: Refused) -> list[str]:
    where = "" if found.path is None else f" ({found.path})"
    shown = [] if found.preview is None else blocker_lines(found.preview)
    return [
        f"Restore refused: {found.reason}{where}",
        *shown,
        "Nothing was installed; the state and the backup are unchanged.",
    ]


def _account(found: IncomingUnverified | IncomingMismatch) -> str:
    if isinstance(found, IncomingMismatch):
        return (
            f"The {found.provider} credentials belong to account {found.found}, but "
            f"the backup is bound to {found.expected}; nothing was installed."
        )
    if found.cause in (None, FailureCause.OWNER_PROOF_UNAVAILABLE):
        why = f". {UNPROVEN_KEY}"
    else:
        why = f" ({found.cause.value})"
    return (
        f"Cannot verify the incoming {found.provider} account{why}; "
        "nothing was installed."
    )


def result_lines(found: RestoreResult) -> list[str]:
    """Describe one restoration result."""
    if isinstance(found, Refused):
        return _refused(found)
    if isinstance(found, Declined):
        return [f"Restore declined ({found.decision.value}); nothing was changed."]
    if isinstance(found, Changed):
        message = (
            f"The {found.difference.value} changed after it was shown; nothing "
            "was installed. Run the command again to review the new scope."
        )
        return [message]
    if isinstance(found, IncomingUnverified | IncomingMismatch):
        return [_account(found)]
    if isinstance(found, PublicationUncertain):
        message = (
            f"Installation is uncertain: {found.reason}. Do not assume the old "
            f"state is still in place; inspect {found.path}, then run "
            "restore-state --resume."
        )
        return [message]
    return [*_installed(found.install), *recovery_lines(found.recovery)]
