#!/usr/bin/env python3
# Imported by the CLI commands which decide where durable state begins.
"""Choose the directory durable state hangs from and describe it; read-only."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.cli.ancestor_climb import ClimbStop, climb, observe
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem, Mount

# Stops which leave the parent entry of the chosen directory unverified.
_GAPS = {
    ClimbStop.UNREADABLE: "{parent} cannot be read.",
    ClimbStop.DEVICE_CHANGE: "{parent} is on another device under the same mount.",
}
_FOUND = {
    ClimbStop.MOUNT_EDGE: ", where a mount begins",
    ClimbStop.NAMESPACE_ROOT: ", the root of the filesystem namespace",
}


@dataclass(frozen=True, slots=True)
class DurableAncestor:
    """The chosen directory, why it was chosen and what was seen there."""

    path: Path
    stop: ClimbStop
    mount: Mount
    identity: tuple[int, int]

    @property
    def requires_declaration(self) -> bool:
        """Say whether the operator must declare the parent entry durable."""
        return self.stop in _GAPS


def storage_notice(ancestor: DurableAncestor) -> str:
    """Return one line of consent text about ``ancestor``.

    Paths are not sanitised; the caller passes the whole line through
    ``line_safe`` once.
    """
    path = ancestor.path
    text = (
        f"Detected storage location: {path}{_FOUND.get(ancestor.stop, '')}. It "
        "must be persistent local storage, available at the same path after every "
        "restart; the program does not check that, so providing it, including "
        "the source of any bind mount, is up to you. The program syncs "
        f"{path} and each directory from there to the state."
    )
    if not ancestor.requires_declaration:
        return text
    reason = _GAPS[ancestor.stop].format(parent=path.parent)
    return (
        f"{text} {reason} The program does not verify or sync the entry for "
        f"{path} in {path.parent}. Answering yes also declares that this entry "
        "was set up and synced to survive a crash before now."
    )


def durable_ancestor(root: Path, fs: Filesystem) -> DurableAncestor:
    """Return the highest readable directory above ``root`` on its mount.

    Publication syncs every directory from the answer down to ``root``. Where
    ``requires_declaration`` is true the caller must have the operator declare
    the answer durable. Nothing is changed.

    Raises ``StateError`` when ``root`` is itself a mount point and ``OSError``
    when the nearest existing directory above ``root`` cannot be read.
    """
    target = root.resolve()
    nearest = next((path for path in target.parents if path.is_dir()), None)
    if nearest is None or (
        target.is_dir() and observe(target, fs)[0] != observe(nearest, fs)[0]
    ):
        message = (
            f"The state directory {target} is a mount point; "
            "set state_dir to a directory inside it"
        )
        raise StateError(message)
    return DurableAncestor(*climb(nearest, fs))
