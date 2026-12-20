#!/usr/bin/env python3
# Inspect the pin directory before SQL, then check availability under writer ownership.
"""Allocate fixed-width names independently of provider and native ID lengths."""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_path_rules import require_plain_path
from compute_ops.core.state.schema import MAX_INTEGER, StateError
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    from pathlib import Path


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
