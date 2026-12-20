#!/usr/bin/env python3
# Run one mount crossing case inside a spawned child's private namespace.
"""Report primitives only, so the parent can assert without sharing mounts."""

import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import mount_namespace
from mount_prepare import fixture
from mount_state import preserved, tree_state, wal_state
from mount_table import CASES

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from multiprocessing.connection import Connection

    from mount_state import Preserved, State, Wal

type Opened = list[tuple[str, str]]
type Report = tuple[str | None, str, Opened, Preserved, State, State, Wal, Wal]


def _chain(error: BaseException) -> str:
    parts: list[str] = []
    current: BaseException | None = error
    while current is not None:
        parts.append(str(current))
        current = current.__cause__
    return " | ".join(parts)


def _copy(target: Path, source: Path) -> None:
    if target.is_dir():
        shutil.copytree(target, source)
    else:
        shutil.copy2(target, source)


def _watch(events: Opened) -> None:
    """Record SQLite connects and database-name opens made after mounting."""

    def hook(event: str, arguments: tuple[object, ...]) -> None:
        opened = event == "open" and DATABASE in str(arguments[0])
        if opened or event == "sqlite3.connect":
            events.append((event, str(arguments[0])))

    sys.addaudithook(hook)


def run(name: str, root: str, conn: Connection) -> None:
    """Child entry point: cover one component with a copy, then use it."""
    try:
        mount_namespace.enter()
    except mount_namespace.NamespaceUnavailableError as error:
        conn.send(str(error))
        return
    case, base = CASES[name], Path(root)
    fixture(base)
    if case.prepare is not None:
        case.prepare(base)
    control = None if case.control is None else case.action(base)
    target, source = case.target(base), base.parent / "mounted"
    _copy(target, source)
    before, copied, wal = preserved(case, base), tree_state(source), wal_state(base)
    opens: Opened = []
    _watch(opens)
    mount_namespace.bind(source, target)
    try:
        outcome = case.action(base)
    except StateError as error:
        outcome = _chain(error)
    seen = list(opens)  # Reading the WAL below must not count as a case open.
    after = (tree_state(source), wal, wal_state(base))
    conn.send((control, outcome, seen, before, copied, *after))
