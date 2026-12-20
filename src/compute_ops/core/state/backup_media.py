#!/usr/bin/env python3
# Name the local filesystem effects that a backup capture may use.
"""Injected so tests use real disposable media with scoped faults."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_space import free_bytes
from compute_ops.core.state.filesystem import native_filesystem

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.filesystem import Filesystem


@dataclass(frozen=True, slots=True)
class BackupMedia:
    """Local filesystem effects used by capture, including the capacity check."""

    filesystem: Filesystem = field(default_factory=native_filesystem)
    available: Callable[[int], int] = free_bytes
