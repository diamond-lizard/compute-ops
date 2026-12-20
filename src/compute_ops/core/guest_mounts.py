#!/usr/bin/env python3
# Read the guest's mount table exactly; imported by the mount check, never run.
"""Reading the guest's own table of mounts exactly, never by guessing.

The kernel's list is read with one constant, read-only command. A mount is
claimed only when one well-formed row has a canonical mount point spelled
exactly like the requested path. Similar paths, aliases, malformed output and
stacked duplicates never claim one.
"""

import re
from io import StringIO
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_inventory import GuestMount
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_observation import LookupResult

GUEST_MOUNTS_COMMAND = "cat /proc/mounts"

_FIELD_COUNT = 6
_ESCAPES = {"040": " ", "011": "\t", "012": "\n", "134": "\\"}
_ENCODED = re.compile(r"(?:[^\\\x00-\x1f\x7f]|\\(?:040|011|012|134))*")
_ESCAPE = re.compile(r"\\([0-7]{3})")
_NUMBER = re.compile(r"[0-9]+")


def decode_field(raw: str) -> str | None:
    """Decode the four escapes the kernel documents; anything else is rejected."""
    if _ENCODED.fullmatch(raw) is None:
        return None
    return _ESCAPE.sub(lambda found: _ESCAPES[found[1]], raw)


def is_canonical(point: str) -> bool:
    """Say whether a mount point is an absolute path spelled exactly one way."""
    if not point.startswith("/") or point.startswith("//"):
        return False
    path = PurePosixPath(point)
    return str(path) == point and ".." not in path.parts


def decode_mount(line: str) -> GuestMount | None:
    """Decode one table line into its mount point and source, if well formed."""
    fields = line.split(" ")
    if len(fields) != _FIELD_COUNT or "" in fields:
        return None
    source, point = decode_field(fields[0]), decode_field(fields[1])
    if source is None or point is None or not is_canonical(point):
        return None
    if any(_NUMBER.fullmatch(counter) is None for counter in fields[4:]):
        return None
    return GuestMount(path=PurePosixPath(point), source=source)


def observe_mount(table: str, mount_path: str) -> LookupResult[GuestMount]:
    """Scan the table once for exactly one row at exactly the requested path.

    The path is compared as spelled, never normalised, and one bad row makes the
    whole table untrustworthy.
    """
    if not table:
        return Inconclusive.FAILED_READ
    found: GuestMount | None = None
    stacked = False
    for line in StringIO(table, newline="\n"):
        mount = decode_mount(line.removesuffix("\n"))
        if mount is None:
            return Inconclusive.FAILED_READ
        if str(mount.path) == mount_path:
            stacked = stacked or found is not None
            found = mount
    if stacked:
        return Inconclusive.AMBIGUOUS_MATCH
    return CompleteNegative() if found is None else ExactMatch(found)
