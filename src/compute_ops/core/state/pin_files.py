#!/usr/bin/env python3
# Build verified pin file evidence from an injected fingerprint reader.
"""Absence and an empty file mean no key yet; nothing unreadable becomes trust."""

from typing import TYPE_CHECKING

from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_paths import pinned_hosts, writer_tree
from compute_ops.core.state.pin_slots import PinSlotError, slot_name

if TYPE_CHECKING:
    import os
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PinTarget

type Reader = Callable[[Path], tuple[str, ...]]
type Inspect = Callable[[], tuple[Path, os.stat_result | None]]


def inspect_slot(owner: WriterLock, slot: int) -> tuple[Path, os.stat_result | None]:
    """Apply the private-file rules to the slot entry; None when it is absent."""
    name = slot_name(slot)
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        return hosts.path / name, hosts.lookup(name)


def identity(info: os.stat_result) -> tuple[int, int, int, int]:
    """Name the exact file generation a reader was allowed to see."""
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def judge(inspect: Inspect, target: PinTarget, reader: Reader) -> PinFile:
    """Describe the slot file as verified evidence, or refuse.

    ``inspect`` applies the private-file rules each time it is called. A
    missing or empty file is verified absence of a key. Otherwise the injected
    reader must return exactly one fingerprint. A group- or world-accessible
    file, a reader failure, zero or several fingerprints, or a file that
    changed while it was read are refusals. An empty string is never returned.
    """
    path, info = inspect()
    if info is None or info.st_size == 0:
        return PinFile(target, None)
    try:
        found = reader(path)
    except (OSError, ValueError) as error:
        message = "Cannot read the pin file fingerprints; inspect the slot"
        raise PinSlotError(message) from error
    after = inspect()[1]
    if after is None or identity(after) != identity(info):
        message = "Pin file changed while it was read; inspect the slot"
        raise PinSlotError(message)
    if len(found) != 1 or not found[0].strip():
        message = "Expected exactly one fingerprint in the pin file; inspect it"
        raise PinSlotError(message)
    return PinFile(target, found[0])


def read_pin(owner: WriterLock, target: PinTarget, reader: Reader) -> PinFile:
    """Judge the slot file under the writer; the reader runs outside every guard."""
    return judge(lambda: inspect_slot(owner, target.slot), target, reader)
