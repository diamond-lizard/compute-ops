#!/usr/bin/env python3
# Describe one pin as a report shows it, never as a grant of anything.
"""A view names the evidence's state and origin; only a proven pin has a path."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pin_evidence import PinSource
    from compute_ops.core.state.report_recovery import PinDiagnosis, PinState


@dataclass(frozen=True, slots=True)
class PinView:
    """The state of one instance's pin, how it was recorded and which key it holds.

    ``source`` is how the key was first recorded: at the rental's bootstrap or
    from an independently verified fingerprint. A carried pin keeps its source
    but this installation never confirmed it. ``path`` is the slot file, set
    only when the pin matches its file exactly and could back a command.
    """

    state: PinState
    source: PinSource | None
    fingerprint: str | None
    path: Path | None


def view_of(found: PinDiagnosis, path: Path | None) -> PinView:
    """Project a diagnosis; a record's own source and fingerprint are kept."""
    saved = found.saved
    if saved is None:
        return PinView(found.state, None, None, path)
    return PinView(found.state, saved.source, saved.file.fingerprint, path)
