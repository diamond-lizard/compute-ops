#!/usr/bin/env python3
# Imported by compute_ops.cli.report_run to decide whether pins can be judged.
"""Choose the identity file that connection evidence is described with."""

from typing import TYPE_CHECKING

from compute_ops.config.effective_values import EffectiveSettingError
from compute_ops.config.operation_fields import SSH_KEY_PATH, operator_key_path

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.config.effective_values import Inputs
    from compute_ops.config.state_inputs import StateInputs


def pin_key_path(inputs: Inputs, found: StateInputs) -> Path | None:
    """Use a filled key setting for pin evidence even where none is required."""
    if found.key_path is not None:
        return found.key_path
    try:
        if inputs.optional(SSH_KEY_PATH) is None:
            return None
        return operator_key_path(inputs)
    except EffectiveSettingError:
        return None
