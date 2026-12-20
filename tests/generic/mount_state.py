#!/usr/bin/env python3
# Fingerprint exactly the state that each mount crossing case must preserve.
"""Compare modes, sizes, mtimes and content, never inode numbers or atimes."""

import hashlib
import stat
from typing import TYPE_CHECKING

from mount_case import Kept, at

from compute_ops.core.state.installation_files import DATABASE

if TYPE_CHECKING:
    from pathlib import Path

    from mount_case import Case

type State = dict[str, tuple[int, int, int, str]]
type Preserved = tuple[set[str], State]
type Wal = tuple[int, str] | None


def tree_state(path: Path) -> State:
    """Fingerprint mode, size, mtime and content below a file or directory."""
    items = [path, *sorted(path.rglob("*"))] if path.is_dir() else [path]
    state: State = {}
    for item in items:
        info = item.lstat()
        regular = stat.S_ISREG(info.st_mode)
        content = hashlib.sha256(item.read_bytes()).hexdigest() if regular else ""
        key = str(item.relative_to(path))
        state[key] = (info.st_mode, info.st_size, info.st_mtime_ns, content)
    return state


def preserved(case: Case, root: Path) -> Preserved:
    """Keep root names as well as the content the case promises to preserve."""
    state: State = {}
    for index, kept in enumerate(case.preserved or (Kept(at()),)):
        observed = tree_state(kept.locate(root)).items()
        state.update((f"{index}:{k}", v) for k, v in observed if k not in kept.volatile)
    return {entry.name for entry in root.iterdir()}, state


def wal_state(root: Path) -> Wal:
    """Fingerprint the active database's WAL, or report that it is absent."""
    path = root / "active" / (DATABASE + "-wal")
    if not path.is_file():
        return None
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def wal_shape(wal: Wal) -> str:
    """Name the WAL situation a case starts from."""
    if wal is None:
        return "absent"
    return "empty" if wal[0] == 0 else "frames"


def wal_kept(before: Wal, after: Wal) -> bool:
    """Keep an existing WAL byte-identical; a new one may only be empty.

    A read-only connection creates an empty WAL, but every commit adds frames.
    """
    if before is None:
        return after is None or after[0] == 0
    return after == before
