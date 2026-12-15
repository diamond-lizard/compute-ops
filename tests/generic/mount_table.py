#!/usr/bin/env python3
# List every managed component covered by a real same-device bind mount.
"""Each case drives a supported public operation, not the comparison function."""

from typing import TYPE_CHECKING

import mount_actions as act
import mount_prepare as prep
from mount_case import Case, Kept, at

from vast_engine.state.installation_files import DATABASE
from vast_engine.state.layout_entries import MARKER, RECEIPT
from vast_engine.state.pin_slots import slot_name

if TYPE_CHECKING:
    from pathlib import Path

_ACTIVE = "active"
_READ_INDEX = frozenset({".", DATABASE + "-wal", DATABASE + "-shm"})


def _stage(root: Path) -> Path:
    return next(root.glob("stage-*"))


def _stage_pins(root: Path) -> Path:
    return _stage(root) / "known-hosts"


def _companion(suffix: str) -> Case:
    return Case(
        at(_ACTIVE, DATABASE + suffix),
        act.database,
        prepare=prep.sidecar(suffix),
        control=DATABASE,
    )


CASES: dict[str, Case] = {
    "writer-lock": Case(at("writer.lock"), act.exclusive),
    "guard-lock": Case(at("installation.lock"), act.grant),
    "active": Case(at(_ACTIVE), act.grant),
    "inspect": Case(at(_ACTIVE), act.inspect),
    "marker": Case(at(_ACTIVE, MARKER), act.grant),
    "database": Case(at(_ACTIVE, DATABASE), act.database, control=DATABASE),
    "wal": _companion("-wal"),
    "shm": _companion("-shm"),
    "journal": _companion("-journal"),
    "known-hosts": Case(at(_ACTIVE, "known-hosts"), act.grant),
    "pin": Case(at(_ACTIVE, "known-hosts", slot_name(1)), act.pin),
    "operations": Case(at(_ACTIVE, "operations"), act.grant),
    "liveness": Case(
        prep.lock_file,
        act.liveness,
        outcome="UNKNOWN",
        prepare=prep.prepare_lock,
        control="INACTIVE",
    ),
    "retirement": Case(
        prep.lock_file, act.retire, prepare=prep.prepare_lock, control=None
    ),
    "disposal": Case(
        _stage_pins,
        act.disposal,
        expected=("disposal pending",),
        prepare=prep.interrupted,
        control=None,
        # The capability probe changes root mtime but must leave no extra names.
        # The confirming read may add WAL index files, changing only active/'s mtime.
        preserved=(Kept(_stage), Kept(at(RECEIPT)), Kept(at(_ACTIVE), _READ_INDEX)),
        # Confirming the incoming installation legitimately opens only its database.
        opens=(("sqlite3.connect", "/active/state.sqlite3"),),
    ),
    "unrelated": Case(
        at("..", "unrelated"),
        act.grant,
        outcome="ok",
        prepare=prep.prepare_unrelated,
    ),
    # A qualified anchor may itself be a mount root.
    "root": Case(at(), act.grant, outcome="ok"),
}
