#!/usr/bin/env python3
# Resolve shared GPU settings without applying an implicit model constraint.
"""Keep hard resource requirements distinct from the optional search model."""

from typing import TYPE_CHECKING

from compute_ops.config.effective_values import Setting
from compute_ops.config.scalar_types import (
    nonblank_text,
    positive_integer,
    positive_number,
)
from compute_ops.providers.base.provider_filters import Requirement

if TYPE_CHECKING:
    from compute_ops.config.effective_values import Inputs

_COUNT = Setting(
    "gpu_count", positive_integer, "expected a positive integer", "--gpu-count"
)
_RAM = Setting(
    "min_gpu_ram_gb",
    positive_number,
    "expected positive finite RAM",
    "--min-gpu-ram-gb",
)
_DISK = Setting("disk_gb", positive_integer, "expected a positive integer", "--disk-gb")
_MODEL = Setting(
    "gpu_model", nonblank_text, "expected a nonblank GPU model", "--gpu-model"
)
GPU_FIELDS = (_COUNT, _RAM, _DISK)
_INSTANCE_OPTIONS = tuple(setting.path for setting in (*GPU_FIELDS, _MODEL))


def instance_options_supplied(inputs: Inputs) -> bool:
    """Check explicit GPU flags, not possibly unrelated file defaults."""
    return any(key in inputs.overrides for key in _INSTANCE_OPTIONS)


def gpu_model(inputs: Inputs) -> str | None:
    """Read an optional model preference for an instance search only."""
    return inputs.optional(_MODEL)


def gpu_requirement(inputs: Inputs) -> Requirement:
    """Read the shared hard GPU, RAM and disk requirements."""
    return Requirement(
        gpu_count=inputs.require(_COUNT),
        vram_per_gpu_gb=inputs.require(_RAM),
        disk_gb=inputs.require(_DISK),
    )
