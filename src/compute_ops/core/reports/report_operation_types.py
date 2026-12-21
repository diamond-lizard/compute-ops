#!/usr/bin/env python3
# Describe active operations in the neutral report.
"""Only work held by a live operation lock; stage and targets are recorded facts."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind


@dataclass(frozen=True, slots=True)
class OperationTarget:
    """A resource that active work is known to touch, with its exact kind."""

    kind: ResourceKind
    ref: ResourceId


@dataclass(frozen=True, slots=True)
class OperationRow:
    """Work held by a live operation lock, at its recorded stage."""

    op_id: str
    provider: str
    purpose: str
    stage: str
    attempts: tuple[str, ...]
    targets: tuple[OperationTarget, ...]
