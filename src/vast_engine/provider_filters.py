"""Separate hard requirements and locally validated search preferences."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True, kw_only=True)
class Requirement:
    """Minimum GPU configuration and exact requested disk allocation."""

    gpu_count: int
    vram_per_gpu_gb: float
    disk_gb: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Filters:
    """Search inputs after provider- and search-mode-specific validation."""

    provider_values: Mapping[str, object]
    gpu_model: str | None = None
