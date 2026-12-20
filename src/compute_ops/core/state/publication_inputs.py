#!/usr/bin/env python3
# Bind protected source identities before staging or resuming a publication.
"""Compare visible ancestry and actual managed entries, not mount IDs or names."""

import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from compute_ops.core.state.publication_traversal import traversed
from compute_ops.core.state.schema import StateError

type Inspect = Callable[[Path], os.stat_result]
type Identity = tuple[int, int]


def _identity(info: os.stat_result) -> Identity:
    return info.st_dev, info.st_ino


def _ancestors(path: Path, inspect: Inspect) -> frozenset[Identity]:
    """Inspect only the path's ancestors, never enumerate backup contents."""
    return frozenset(_identity(inspect(parent)) for parent in path.parents)


@dataclass(frozen=True, slots=True)
class Witness:
    """Remember the endpoint separately: sibling trees may share ancestors."""

    location: Path
    resolved: Path
    endpoint: Identity
    dependencies: frozenset[Identity]


def _observe(root: Path, location: Path, inspect: Inspect) -> Witness:
    try:
        resolved = location.resolve(strict=True)
        info = inspect(resolved)
        endpoint = _identity(info)
        if endpoint == _identity(root.stat()) or endpoint in _ancestors(root, inspect):
            message = "Protected input contains the publication root"
            raise StateError(message)
        if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
            message = "Protected input must be a directory or regular file"
            raise StateError(message)
        required = os.R_OK | os.X_OK if stat.S_ISDIR(info.st_mode) else os.R_OK
        if os.access not in os.supports_effective_ids or not os.access(
            location, required, effective_ids=True
        ):
            message = f"Cannot verify protected input access at {location}"
            raise StateError(message)
        route = (_identity(step) for step in traversed(location, resolved))
        dependencies = _ancestors(resolved, inspect).union(route)
        return Witness(location, resolved, endpoint, dependencies)
    except (OSError, NotImplementedError) as error:
        message = f"Cannot verify protected input {location}; preserve state"
        raise StateError(message) from error


@dataclass(frozen=True, slots=True)
class Protection:
    """Keep the input witnesses for one guarded attempt and reject stale paths."""

    witnesses: tuple[Witness, ...]
    identities: frozenset[Identity]
    inspect: Inspect

    @classmethod
    def capture(
        cls, root: Path, paths: tuple[Path, ...], inspect: Inspect
    ) -> Protection:
        """Capture declared inputs before publication can change their names."""
        witnesses = tuple(_observe(root, path, inspect) for path in paths)
        identities = {item.endpoint for item in witnesses}
        for item in witnesses:
            identities.update(item.dependencies)
        return cls(witnesses, frozenset(identities), inspect)

    def require_separate(self, root: Path, name: str) -> None:
        """Check even prospective destinations without assuming they exist."""
        if not self.witnesses:
            return
        target = root / name
        if any(_observe(root, w.location, self.inspect) != w for w in self.witnesses):
            message = "Protected input changed; repeat preflight"
            raise StateError(message)
        if any(item.resolved.is_relative_to(target) for item in self.witnesses):
            message = f"Protected input overlaps {target}"
            raise StateError(message)

    def exclude(self, info: os.stat_result) -> None:
        """Refuse aliases of pinned directories or individually mounted files."""
        if _identity(info) in self.identities:
            message = "Protected input overlaps a managed installation object"
            raise StateError(message)
