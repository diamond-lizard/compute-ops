#!/usr/bin/env python3
# Resolve only the inputs needed by a local state operation.
"""State readers never fall back to XDG or inspect a credential setting."""

from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.config.effective_values import EffectiveSettingError, Setting
from compute_ops.config.scalar_types import nonblank_text

if TYPE_CHECKING:
    from compute_ops.config.effective_values import Inputs


STATE_DIR = Setting("state_dir", nonblank_text, "expected a nonblank path")


def local_state_dir(inputs: Inputs, *, home: Path | None = None) -> Path:
    """Use exactly the configured state path, expanding a leading tilde."""
    path = Path(inputs.require(STATE_DIR))
    if home is not None and path.parts[:1] == ("~",):
        return home.joinpath(*path.parts[1:])
    try:
        return path.expanduser()
    except RuntimeError, ValueError:  # ValueError: a NUL or lone surrogate
        raise EffectiveSettingError(
            STATE_DIR.path, "could not expand the configured home"
        ) from None
