#!/usr/bin/env python3
# Imported by failed-rental reports: say that a volume goes after its instance.
"""Words only: the instance is named from the evidence given, never looked up."""

from dataclasses import replace
from typing import TYPE_CHECKING, Any, ClassVar, Final, Protocol

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import destroy_command
from compute_ops.core.instance_names import qualified
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.cleanup_origins import Origin
    from compute_ops.providers.base.identity import ResourceId


class Reported(Protocol):
    """What ordering reads of one resource's report."""

    __dataclass_fields__: ClassVar[dict[str, Any]]

    @property
    def kind(self) -> ResourceKind:
        """Say which kind of resource is reported."""

    @property
    def identity(self) -> ResourceId | None:
        """Return the ID, once one is known."""

    @property
    def label(self) -> str | None:
        """Return the creation's label, if this rental created it."""

    @property
    def detail(self) -> str:
        """Return the text shown."""


def only_after(name: str) -> str:
    """Say a volume is deleted only after ``name`` is gone."""
    return f", only after {name} is gone"


# Said of a volume whose instance is not known where the advice is worded.
AFTER_USER: Final = only_after("every instance using it")
# An unresolved instance's volume is deleted only once its attempt is released.
_RELEASED: Final = " is released with forget --rental-attempt"


def after_users(machine: Origin | None) -> str:
    """Say every user goes first, and an unresolved rental attempt is released."""
    if machine is None or machine.identity is not None:
        return AFTER_USER
    return f"{AFTER_USER} and the rental attempt for label {machine.label}{_RELEASED}"


def any_user_command(target: Target, command: str) -> str:
    """Give the command which deletes a target whose own instance is unknown."""
    said = destroy_command(target, command)
    return f"{said}{AFTER_USER}" if target.kind is ResourceKind.VOLUME else said


def after_instance(identity: ResourceId | None, label: str | None) -> str:
    """Name the instance which goes first, by ID or by its creation's label."""
    if identity is None:
        gone = f"the instance with label {label}"
        return f"{only_after(gone)} and its rental attempt{_RELEASED}"
    return only_after(f"instance {qualified(identity)}")


def after_held(reports: tuple[Reported, ...]) -> str:
    """Empty when no report holds an instance: it is gone, or there was none."""
    for made in reports:
        if made.kind is ResourceKind.INSTANCE:
            return after_instance(made.identity, made.label)
    return ""


def advice(target: Target, command: str, after: str) -> str:
    """Give the command which deletes the target; a volume's says what goes first."""
    said = f"to delete: {destroy_command(target, command)}"
    return f"{said}{after}" if target.kind is ResourceKind.VOLUME else said


def ordered[R: Reported](reports: tuple[R, ...], command: str) -> tuple[R, ...]:
    """Add the order to a volume's text which names its command but no condition."""
    if not (after := after_held(reports)):
        return reports
    return tuple(
        replace(r, detail=f"{r.detail}{after}")
        if r.kind is ResourceKind.VOLUME
        and r.identity is not None
        and AFTER_USER not in r.detail
        and destroy_command(Target(r.identity, r.kind), command) in r.detail
        else r
        for r in reports
    )
