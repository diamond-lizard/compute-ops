#!/usr/bin/env python3
# Imported by the resource command runners once their settings are validated.
"""Replace the configured state path by where it really leads."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.state.state_root import real_root

if TYPE_CHECKING:
    from compute_ops.config.state_inputs import StateInputs


def located(found: StateInputs) -> StateInputs:
    """Return the settings with their state directory resolved.

    Call it once per command and use only the result for state access. Raises
    ``StateError`` for a path which cannot be a state directory; creates nothing.
    """
    return replace(found, state_dir=real_root(found.state_dir))
