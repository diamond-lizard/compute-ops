#!/usr/bin/env python3
# Build the receipt from what was actually acknowledged and when; never run.
"""Gap text names real parts; times are the clock readings of each answer."""

from typing import TYPE_CHECKING

from compute_ops.core.state.recovery import AccountChange, RestoreReceipt

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_consent import Consents
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.recovery.preflight_gap_types import InspectionGap
    from compute_ops.providers.base.verified_account import VerifiedAccount


def gap_text(gaps: tuple[InspectionGap, ...]) -> str:
    """Name each unread outgoing part by section, reason, path and local ID."""
    parts = {
        f"{g.section.value}:{g.reason.value}:{g.path}:{g.subject or '-'}" for g in gaps
    }
    return "; ".join(sorted(parts))


def build_receipt(
    *,
    snapshot_id: str,
    now: int,
    found: Comparison,
    consents: Consents,
    proofs: tuple[VerifiedAccount, ...],
) -> RestoreReceipt:
    """Record the approved facts; storage checks each change independently."""
    at = consents.account_at
    changes = (
        ()
        if at is None
        else tuple(
            AccountChange(old_account=t.outgoing, incoming=proof, acknowledged_at=at)
            for t, proof in zip(found.transitions, proofs, strict=True)
        )
    )
    return RestoreReceipt(
        snapshot_id=snapshot_id,
        installed_at=now,
        inspection_gap=gap_text(found.outgoing_gaps) if consents.uncertain else None,
        progress_loss_ack_at=consents.progress_at,
        changes=changes,
    )
