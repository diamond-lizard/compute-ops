#!/usr/bin/env python3
# Identify reserved root entries without reading legacy data or opening SQLite.
"""Allow unrelated siblings but never treat a damaged managed root as new."""

import os
from dataclasses import dataclass
from typing import Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import private_file
from compute_ops.core.state.schema import StateError

WRITER: Final = "writer.lock"
GUARD: Final = "installation.lock"
RECEIPT: Final = "publication.v1"
MARKER: Final = "managed.v1"
STAGE: Final = "stage-"
_TEMP: Final = "publication-tmp-"
_LEGACY: Final = frozenset(
    {"instances.json", "volumes.json", "attempts.json", "host-keys.json", "known-hosts"}
)
_RESERVED: Final = frozenset({WRITER, GUARD, RECEIPT, "active"})


@dataclass(frozen=True, slots=True)
class Entries:
    """Names below one pinned root, not permission to act on them."""

    names: frozenset[str]
    stages: tuple[str, ...]

    @property
    def managed(self) -> bool:
        """Include evidence surviving the disappearance of the active tree."""
        return "active" in self.names or RECEIPT in self.names or bool(self.stages)

    def require_coordination(self, directory: int) -> None:
        """Refuse missing or unsafe coordination over managed state."""
        if WRITER in self.names:
            private_file(directory, WRITER)
        elif self.managed or GUARD in self.names:
            message = "Missing writer.lock in managed state; inspect the root"
            raise StateError(message)
        if GUARD in self.names:
            private_file(directory, GUARD)
        elif self.managed:
            message = "Cannot guard managed state without installation.lock"
            raise StateError(message)


def is_reserved(name: str) -> bool:
    """Name any root entry owned by publication or legacy state, in any casing."""
    key = name.casefold()
    return key in _LEGACY or key in _RESERVED or key.startswith((STAGE, _TEMP))


def entries(directory: int) -> Entries:
    """Recognise legacy conflicts and interrupted root writes by name alone."""
    reserved = set()
    stages = []
    for name in os.listdir(directory):
        key = name.casefold()
        if key in _LEGACY or _old_area(directory, name):
            message = f"Legacy state at {name}; select a separate root and reconcile"
            raise StateError(message)
        if key.startswith(_TEMP):
            message = "Interrupted publication receipt; inspect the state directory"
            raise StateError(message)
        if key not in _RESERVED and not key.startswith(STAGE):
            continue
        _require_spelling(name, key)
        reserved.add(name)
        if name.startswith(STAGE):
            stages.append(name)
    return Entries(frozenset(reserved), tuple(sorted(stages)))


def _old_area(directory: int, name: str) -> bool:
    if name not in ("development", "production"):
        return False
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        with (
            descriptor(name, flags, directory=directory) as child,
            os.scandir(child) as files,
        ):
            return any(item.name.casefold() in _LEGACY for item in files)
    except NotADirectoryError:
        return False


def _require_spelling(name: str, key: str) -> None:
    if name != key:
        message = f"Ambiguous reserved state name: {name}"
        raise StateError(message)
