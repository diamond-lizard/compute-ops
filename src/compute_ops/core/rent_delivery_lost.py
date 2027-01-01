#!/usr/bin/env python3
# Report a failed rental when cleaning up after it, or releasing it, failed too.
"""Worded from memory alone: the state may be unreadable and is not consulted."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import destroy_command
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.volume_order_text import after_instance
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.rent_delivery_sent import Dispatched, Made
    from compute_ops.core.rent_delivery_types import Delivery


def _left(
    kind: ResourceKind, made: Made, sent: Dispatched, command: str, after: str
) -> str:
    """Say what may still exist and what to do; ``after`` orders a volume."""
    ref = made.identity
    if ref is None:
        name, undo = f"the {kind.value} with label {made.label}", ""
    else:
        target = Target(ref, kind)
        name = f"{kind.value} {target.qualified} (label {made.label})"
        undo = destroy_command(target, command)
    if kind in sent.deletes:
        said = (
            f"Deletion of {name} could not be confirmed here: check the Vast console "
            "first."
        )
        if ref is None:
            return f"{said} Destroy it there only if it is still listed."
        return (
            f"{said} Only if it is still listed there, destroy it there, or run "
            f"`{undo}` once the local problem is solved{after}."
        )
    said = (
        f"{name[0].upper()}{name[1:]} was not destroyed; it may still exist and be "
        "billing."
    )
    if ref is None:
        return (
            f"{said} Its ID is not known here: find that label in the Vast console "
            f"and destroy it there. Once the local problem is solved, `{command} "
            "status` shows what is recorded."
        )
    return (
        f"{said} Destroy it in the Vast console, or run `{undo}` once the local "
        f"problem is solved{after}."
    )


def lost(why: str, failed: Exception, sent: Dispatched, command: str) -> str:
    """Word both reasons and every resource a create request may have made."""
    order = (ResourceKind.INSTANCE, ResourceKind.VOLUME)
    server, after = sent.creates.get(ResourceKind.INSTANCE), ""
    # A volume delete sent after the instance's own shows the instance was gone.
    if server is not None and not sent.deletes.issuperset(order):
        after = after_instance(server.identity, server.label)
    held = [
        _left(kind, made, sent, command, after if kind is ResourceKind.VOLUME else "")
        for kind in order
        if (made := sent.creates.get(kind)) is not None
    ]
    held = held or ["No create request is known to have made anything."]
    return " ".join([f"{why}; cleanup failed too: {reason(failed)}.", *held])


def unreleased(
    done: Delivery, failed: Exception, command: str, named: str = ""
) -> Delivery:
    """Keep the delivery when the rental's lock or writer could not be released."""
    why = f"releasing the rental's lock failed: {reason(failed)}"
    own = f" (this rental: {named})" if named else ""
    if done.status is Status.READY:
        note = f"{why}. The rental is ready and billing{own}; check `{command} status`."
    else:
        note = f"{why}{own}; check `{command} status` and the Vast console."
    return replace(done, detail=f"{done.detail}; {note}")


def not_destroyed(sent: Dispatched, pin: str, command: str) -> str:
    """Say that an unverifiable host key file stopped the instance's cleanup."""
    made = sent.creates.get(ResourceKind.INSTANCE)
    if made is None or made.identity is None:
        return f"the instance was not destroyed, because of its host key file ({pin})"
    target = Target(made.identity, ResourceKind.INSTANCE)
    return (
        f"instance {target.qualified} was not destroyed, because its host key "
        f"file could not be verified ({pin}). Destroy it in the Vast console or "
        f"with `{destroy_command(target, command)}`"
    )
