#!/usr/bin/env python3
# Word what earlier rentals and deletions did, and how to remove what survives.
"""No command for the unidentified, retained, kept, gone or undestroyable."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import Status, destroy_command
from compute_ops.core.instance_names import qualified
from compute_ops.core.misfit_text import UNDESTROYABLE
from compute_ops.core.rent_report import cleanup_lines
from compute_ops.core.rent_standing import undecided
from compute_ops.core.rental_cleanup_describe import NOT_GONE
from compute_ops.core.rental_repair_pin import PinRepair
from compute_ops.core.rental_resource_report import Holding
from compute_ops.core.volume_order_text import AFTER_USER, after_held
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.destroy_resume_results import Result
    from compute_ops.core.rent_report import Prior
    from compute_ops.core.rental_recovery_report import Handled
    from compute_ops.core.rental_resource_report import ResourceReport


def _removing(text: str, target: Target, command: str, after: str) -> str:
    """Add the command which removes the target, unless the text already has it.

    ``after`` says what must be gone first and applies to a volume only.
    """
    if NOT_GONE in text or UNDESTROYABLE in text:
        return text
    advice = destroy_command(target, command)
    if advice not in text:
        text = f"{text}; to delete: {advice}"
    said = after in text or AFTER_USER in text
    if target.kind is ResourceKind.VOLUME and not said:
        text = f"{text}{after}"
    return text


def _resource_lines(reports: tuple[ResourceReport, ...], command: str) -> list[str]:
    """Say what each resource is, the instance first, as the reports are ordered."""
    after = after_held(reports)
    return [
        _removing(r.detail, Target(found, r.kind), command, after)
        if r.holding is Holding.SURVIVING and (found := r.identity) is not None
        else r.detail
        for r in reports
    ]


def _deletion_line(result: Result, command: str) -> str:
    """Say how one resumed deletion stands; another account's is not advised."""
    if result.settled or result.status in (Status.ACCOUNT, Status.UNRESOLVED):
        return result.detail
    return _removing(result.detail, result.target, command, AFTER_USER)


def _handled(item: Handled, command: str) -> list[str]:
    lines = [f"  {s.kind} {s.label}: {s.outcome}{s.named}" for s in item.rechecks]
    lines += [f"  skipped: {item.skipped}"] if item.skipped else []
    if item.pin.outcome is not PinRepair.NONE:
        lines.append(f"  pin {item.pin.outcome.value}: {item.pin.detail}")
    lines += ["  readiness bookkeeping finished"] if item.completed else []
    if item.pin.outcome is PinRepair.REFUSED and item.resources:  # may prove ready
        lines += [f"  {r.detail}" for r in item.resources] + [undecided(command)]
    else:
        lines += [f"  {line}" for line in _resource_lines(item.resources, command)]
    if item.cleanup is not None:
        found, late = cleanup_lines(item.cleanup), item.cleanup.late
        if late is not None:  # the last cleanup line
            target = Target(late.identity, late.kind)
            found[-1] = _removing(found[-1], target, command, AFTER_USER)
        said = {r.detail for r in item.resources}
        lines += [f"  {line}" for line in found if line not in said]
    return [f"Earlier rental {item.op_id}:", *lines] if lines else []


def prior_lines(prior: Prior) -> list[str]:
    """Describe earlier deletions, rechecked rentals and late released labels."""
    command = prior.tool.command_name
    done = (_deletion_line(result, command) for result in prior.deletions)
    lines = [f"Earlier deletion: {line}" for line in done]
    for item in prior.recovery.handled:
        lines += _handled(item, command)
    for late in prior.recovery.late:
        text = (
            f"Released {late.kind.value} label {late.label} (attempt "
            f"{late.release.attempt_id}, {late.release.reason.value}) now exists as "
            f"{qualified(late.found)}; this run did not adopt it"
        )
        target = Target(late.found, late.kind)
        lines.append(_removing(text, target, command, AFTER_USER))
    if n := prior.recovery.unchecked:
        lines.append(f"{n} released label(s) could not be read conclusively")
    return lines
