#!/usr/bin/env python3
# Imported by failed-rental reports which send the operator to the console.
"""A record outlives a console destroy; forgetting waits until Vast omits it."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import destroy_command, forget_command
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.rent_delivery_sent import Dispatched


def forget_after_console(sent: Dispatched, command: str) -> list[str]:
    """Say, once for all resources, how to discard what a console destroy leaves."""
    order = (ResourceKind.INSTANCE, ResourceKind.VOLUME)
    creates = [(k, made) for k in order if (made := sent.creates.get(k)) is not None]
    named = [
        f"`{forget_command(Target(made.identity, kind), command)}`"
        for kind, made in creates
        if made.identity is not None
    ]
    said = []
    if named:
        said.append(
            "Once Vast no longer lists what you destroyed in its console, discard a "
            f"record still kept of it with {' or '.join(named)}."
        )
    if any(made.identity is None for _, made in creates):
        said.append(
            "For a creation which stays unresolved, the next rent-instance names "
            "the `forget` command which releases it."
        )
    return said


def not_destroyed(sent: Dispatched, pin: str, command: str) -> str:
    """Say that an unverifiable host key file stopped the instance's cleanup."""
    made = sent.creates.get(ResourceKind.INSTANCE)
    if made is None or made.identity is None:
        return f"the instance was not destroyed, because of its host key file ({pin})"
    target = Target(made.identity, ResourceKind.INSTANCE)
    return (
        f"instance {target.qualified} was not destroyed, because its host key "
        f"file could not be verified ({pin}). Destroy it in the Vast console or "
        f"with `{destroy_command(target, command)}`. After a console destroy, once "
        "Vast no longer lists it, discard its record with "
        f"`{forget_command(target, command)}`"
    )
