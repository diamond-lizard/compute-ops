#!/usr/bin/env python3
# Inspect the pin directory before SQL, then check availability under writer ownership.
"""Allocate fixed-width names independently of provider and native ID lengths."""

import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from vast_engine.identity import ResourceId
from vast_engine.state.pin_path_rules import require_plain_path
from vast_engine.state.schema import MAX_INTEGER, StateError
from vast_engine.state.values import checked_integer


class PinSlotError(StateError):
    """No safe local pin reservation is possible."""


def slot_name(slot: int) -> str:
    """Render a positive signed SQLite integer as a fixed-width filename."""
    return f"{checked_integer(slot, minimum=1):016x}"


def check_bounds(directory: Path, name_max: int, path_max: int) -> None:
    """Check filename bytes and the absolute path including its NUL terminator."""
    sample = slot_name(MAX_INTEGER)
    if not directory.is_absolute() or len(sample) > name_max:
        message = "A full pin filename must fit the absolute known-hosts directory"
        raise PinSlotError(message)
    if len(os.fsencode(directory / sample)) >= path_max:
        message = "Pin path too long; select a shorter state directory"
        raise PinSlotError(message)
    require_plain_path(str(directory), PinSlotError)


@dataclass(frozen=True, slots=True)
class PinInventory:
    """Names observed under the outer lock, including files with no local record."""

    names: frozenset[str]


def inspect_pins(active: Path) -> PinInventory:
    """Collect fresh filesystem evidence before dispatch or assignment, outside SQL."""
    directory = active / "known-hosts"
    if directory.is_symlink() or not directory.is_dir():
        message = "Expected a managed known-hosts directory"
        raise PinSlotError(message)
    try:
        check_bounds(
            directory,
            os.pathconf(directory, "PC_NAME_MAX"),
            os.pathconf(directory, "PC_PATH_MAX"),
        )
        names = frozenset(item.name.casefold() for item in directory.iterdir())
    except OSError as error:
        message = "Cannot verify known-hosts inventory or filesystem limits"
        raise PinSlotError(message) from error
    if not os.access(directory, os.W_OK | os.X_OK):
        message = "Write and search access required for known-hosts"
        raise PinSlotError(message)
    return PinInventory(names)


def next_slot(db: sqlite3.Connection, pins: PinInventory) -> int:
    """Exclude all allocated slots, including tombstones, and reject stray files."""
    last = db.execute("SELECT coalesce(max(slot), 0) FROM pin_slot").fetchone()[0]
    if last >= MAX_INTEGER:
        message = "Pin slots exhausted; cannot allocate another instance"
        raise PinSlotError(message)
    slot = checked_integer(last) + 1
    if slot_name(slot) in pins.names:
        message = "Next pin path is occupied; reconcile the existing evidence"
        raise PinSlotError(message)
    return slot


def allocate_slot(
    db: sqlite3.Connection,
    instance: ResourceId,
    pins: PinInventory | None,
    at: int,
) -> int:
    """Reserve a never-used slot in the transaction recording this instance."""
    if pins is None:
        message = "No verified pin directory inventory"
        raise PinSlotError(message)
    slot = next_slot(db, pins)
    try:
        db.execute(
            "INSERT INTO pin_slot (slot, provider, instance_id, state, allocated_at) "
            "VALUES (?, ?, ?, 'active', ?)",
            (slot, instance.provider, instance.native_id, at),
        )
    except sqlite3.IntegrityError as error:
        message = "Conflicting pin reservation; reconcile before recording the instance"
        raise PinSlotError(message) from error
    return slot
