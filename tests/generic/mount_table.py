#!/usr/bin/env python3
# List every managed component covered by a real same-device bind mount.
"""Each case drives a supported public operation, not the comparison function."""

from typing import TYPE_CHECKING

import mount_actions as act
import mount_prepare as prep
from mount_case import Case, Kept, at

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.pin_slots import slot_name

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

_ACTIVE = "active"
# The WAL is compared separately; readers legitimately update the -shm index.
_READ_INDEX = frozenset({".", DATABASE + "-wal", DATABASE + "-shm"})
# Confirming the incoming installation may only open its database read-only.
_CONFIRM = (("sqlite3.connect", f"/{_ACTIVE}/{DATABASE}", "ro"),)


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


def _disposal(prepare: Callable[[Path], None], wal: str) -> Case:
    # The capability probe changes root mtime but must leave no extra names.
    keep = (Kept(_stage), Kept(at(RECEIPT)), Kept(at(_ACTIVE), _READ_INDEX))
    return Case(
        _stage_pins,
        act.disposal,
        expected=("disposal pending",),
        prepare=prepare,
        control=None,
        preserved=keep,
        opens=_CONFIRM,
        wal=wal,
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
    "disposal": _disposal(prep.interrupted, "absent"),
    "disposal-read": _disposal(prep.read_before_disposal, "empty"),
    "disposal-frames": _disposal(prep.frames_before_disposal, "frames"),
    "unrelated": Case(
        at("..", "unrelated"),
        act.grant,
        outcome="ok",
        prepare=prep.prepare_unrelated,
    ),
    # A qualified anchor may itself be a mount root.
    "root": Case(at(), act.grant, outcome="ok"),
}
