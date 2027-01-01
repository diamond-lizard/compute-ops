#!/usr/bin/env python3
# Imported by the cleanup report: name one target's ledger state.
"""A delete acknowledged but not confirmed is never worded as spent tries."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import (
    BILLING,
    Result,
    Status,
    destroy_command,
    what,
)
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import key_warning

if TYPE_CHECKING:
    from compute_ops.core.state.cleanup_origins import Origin
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import Sighted

SETTLED = {"deleted": Status.DELETED, "gone": Status.GONE}
NOT_GONE = "is not known to be gone"  # a volume so kept gets no delete advice


def kept_volume(
    machine: Origin | None, kind: ResourceKind, volume: ResourceId
) -> str | None:
    """Say a fresh volume is kept while its acknowledged instance is unconfirmed."""
    if kind is not ResourceKind.VOLUME or machine is None or machine.identity is None:
        return None
    if machine.gone or not machine.acknowledged:
        return None
    disk = Target(volume, kind).qualified
    server = Target(machine.identity, ResourceKind.INSTANCE).qualified
    why = f"instance {server} {NOT_GONE}"
    return f"volume {disk} is kept: {why}; {BILLING}"


def volume_note(
    work: Cleanup,
    kind: ResourceKind,
    volume: ResourceId,
    result: Result | None,
    command: str,
) -> str | None:
    """Return what replaces a fresh volume's ledger state: why cleanup keeps it."""
    origin = work.volume
    if kind is not ResourceKind.VOLUME or origin is None:
        return None
    if work.volume_policy not in ("settled", "retired") or origin.exhausted:
        return kept_volume(work.instance, kind, volume)
    if result is not None and result.status is Status.BLOCKED:
        return result.detail
    said = f"{what(Target(volume, kind))} is kept and may still exist and be billing"
    return f"{said}; to delete: {destroy_command(Target(volume, kind), command)}"


def describe(
    target: Target,
    state: str,
    reply: str | None,
    proof: Sighted,
    *,
    again: str | None = None,
) -> Result:
    """Name a target's ledger state, with the last reply when it was not deleted.

    ``again`` is given for an acknowledged, unconfirmed delete: the command
    which sends a new one. ``proof`` says what to add of the key to an instance
    found gone.
    """
    if state in SETTLED:
        text = f"{what(target)} is {state}"
        sighted = proof.sees_every_instance
        warning = key_warning(target.kind, sees_every_instance=sighted)
        instance = target.kind is ResourceKind.INSTANCE
        if state == "gone" and instance and warning:
            text = f"{text}. {warning}"
        return Result(target, SETTLED[state], text)
    if again is not None:
        text = (
            f"the deletion of {what(target)} was acknowledged, but no listing has "
            f"confirmed it; {BILLING}. It is not deleted again automatically; to "
            f"send a new delete, run '{again}'"
        )
        return Result(target, Status.ACKNOWLEDGED, text)
    last = f"; last reply {reply}" if reply else ""
    if state == "exhausted":
        text = f"no tries remain for {what(target)}{last}; {BILLING}"
        return Result(target, Status.EXHAUSTED, text)
    text = f"{what(target)} is not confirmed gone{last}; {BILLING}"
    return Result(target, Status.UNKNOWN, text)
