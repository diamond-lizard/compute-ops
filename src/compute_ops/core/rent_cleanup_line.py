#!/usr/bin/env python3
# Imported by a failed delivery's cleanup: word what it says as it starts.
"""Nothing is promised which the cleanup may not do, and no read stops a line."""

import sqlite3
from typing import TYPE_CHECKING, Final

from compute_ops.core.instance_names import qualified
from compute_ops.core.rent_delivery_stages import key_pending, unresolved_create
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.ssh_wording import bounded_line
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.rent_delivery_sent import Dispatched
    from compute_ops.core.rent_flow import Flow

_HELD: Final = "Ctrl-C now: one press does not stop this, a second one does"
_NEXT: Final = "Ctrl-C now: the next press stops this"
_THEIRS: Final = "What Ctrl-C does now depends on the program which runs compute-ops"
_DELETES: Final = "what is not yet deleted may then keep billing"
_KEEPS: Final = "the rental may then keep billing"
_LOCAL: Final = (StateError, OSError, sqlite3.Error)  # their text has no limit


def _named(sent: Dispatched) -> str:
    """Name what the create requests may have made, by ID where one is known."""
    found = []
    for kind in (ResourceKind.INSTANCE, ResourceKind.VOLUME):
        if (made := sent.creates.get(kind)) is None:
            continue
        if made.identity is None:
            found.append(f"any {kind.value} with label {made.label} (no ID is known)")
        else:
            found.append(f"{kind.value} {qualified(made.identity)}")
    return ", ".join(found)


def _action(flow: Flow, named: str) -> tuple[str, str]:
    """Say what cleanup is about to do, and what stopping it may leave."""
    try:
        if unresolved_create(flow):
            said = "The create is unresolved, so nothing is deleted now"
            return f"{said}. May exist and bill: {named}", ""
        if key_pending(flow):
            said = "compute-ops now checks the saved host key, then deletes or keeps"
            return f"{said} the rental: {named}", _KEEPS
    except Exception:  # noqa: BLE001 - true whatever the state holds
        return f"compute-ops now cleans up what it can: {named}", _KEEPS
    said = "compute-ops now tries to delete what this rental created"
    return f"{said}: {named}", _DELETES


def _press(flow: Flow, *, held: bool, default: bool) -> str:
    """Say what Ctrl-C does now; after a held press the next one stops."""
    if held and not flow.ctrl_c.pressed:
        return _HELD
    return _NEXT if default else _THEIRS


def start_line(flow: Flow, why: str, *, held: bool, default: bool) -> str:
    """Word why delivery ended, what cleanup is about to do and what Ctrl-C does.

    ``default`` says that Python's handler was in place, ``held`` that it was
    replaced. Ctrl-C is judged last, after the reads.
    """
    local = isinstance(flow.ending, _LOCAL)
    said = (bounded_line(why) if local else line_safe(why)).rstrip(".")
    named = _named(flow.sent)
    if flow.facts is not None:
        press = _press(flow, held=held, default=default)
        return (
            f"{said}. Already recorded as ready: {named}. Nothing of this rental is "
            f"deleted; compute-ops settles its records. {press}."
        )
    action, left = _action(flow, named)
    press = _press(flow, held=held, default=default)
    if left and press != _THEIRS:
        press = f"{press}, and {left}"
    return f"Rental startup ended: {said}. {action}. {press}."


def held_line(flow: Flow) -> str:
    """Say that the press was noted; the newline leaves any progress bar behind.

    A deletion is named only once a delete has been sent.
    """
    deleting = bool(flow.sent.deletes)
    what, left = ("deletion", _DELETES) if deleting else ("cleanup", _KEEPS)
    again = "Press Ctrl-C again to stop it"
    return f"\nCtrl-C noted: the {what} continues. {again}; {left}."
