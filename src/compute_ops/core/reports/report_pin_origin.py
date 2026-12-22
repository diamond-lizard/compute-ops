#!/usr/bin/env python3
# Word a pin's origin for both reports without implying readiness or reach.
"""Independent, bootstrap and restored evidence are told apart; none is readiness."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.pin_evidence import PinSource
from compute_ops.core.state.report_recovery import PinState

if TYPE_CHECKING:
    from compute_ops.core.reports.report_pin_evidence import PinView
    from compute_ops.core.reports.report_types import Report

_HOW = {
    PinSource.BOOTSTRAP: "when the rental first connected",
    PinSource.INDEPENDENT: "from an independently verified fingerprint",
}
_FIXED = {
    PinState.MISSING: "no host key is recorded",
    PinState.PENDING: (
        "a host-key write is pending; inspect and resolve it before recording "
        "another key"
    ),
    PinState.CONFLICT: (
        "recorded evidence conflicts with the endpoint or the key file; inspect "
        "it, and replace a key only through a deliberate record-host-key that "
        "names both fingerprints"
    ),
}
_READINESS = "this is not historical readiness"


def pin_note(view: PinView) -> str:
    """Explain the evidence in words; a command is never part of the note."""
    how = "" if view.source is None else f" {_HOW[view.source]}"
    if view.state is PinState.ORDINARY:
        return f"recorded by this installation{how}; {_READINESS}"
    if view.state is PinState.CARRIED:
        return (
            f"carried from a restored installation, recorded{how}; this "
            f"installation never confirmed it, and {_READINESS}"
        )
    return _FIXED[view.state]


def pin_object(view: PinView | None) -> dict[str, object] | None:
    """Return the pin's state, original source and key, or null when unjudged."""
    if view is None:
        return None
    return {
        "state": view.state.value,
        "source": None if view.source is None else view.source.value,
        "fingerprint": view.fingerprint,
        "note": pin_note(view),
    }


def pin_section(report: Report) -> str:
    """List each judged pin except a missing one, whose hint is in the reach list."""
    lines = []
    for row in report.resources:
        view = None if row.connection is None else row.connection.pin
        if view is not None and view.state is not PinState.MISSING:
            note = line_safe(pin_note(view))
            lines.append(f"- {qualified(row.ref)}: {view.state.value}: {note}")
    return "## Host keys\n\n" + "\n".join(lines) if lines else ""
