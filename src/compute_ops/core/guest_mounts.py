#!/usr/bin/env python3
# Read the guest's mount table exactly; imported by the mount check, never run.
"""Reading the guest's own table of mounts exactly, never by guessing.

The kernel's ``mountinfo`` list is read with one constant, read-only command; it
also gives the directory each mount is taken from. A mount is
claimed only when one well-formed row has a canonical mount point spelled
exactly like the requested path. Similar paths, aliases, malformed output and
stacked duplicates never claim one.
"""

import re
from io import StringIO
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from compute_ops.core.guest_path import is_canonical_path
from compute_ops.providers.base.provider_inventory import GuestMount
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_observation import LookupResult

GUEST_MOUNTS_COMMAND = "cat /proc/self/mountinfo"

_FIXED_FIELDS = 6  # ID, parent, device, root, mount point and options
_TAIL_FIELDS = 4  # separator, type, source and superblock options
_ESCAPES = {"040": " ", "011": "\t", "012": "\n", "134": "\\"}
_ENCODED = re.compile(r"(?:[^\\\x00-\x1f\x7f]|\\(?:040|011|012|134))*")
_ESCAPE = re.compile(r"\\([0-7]{3})")
_NUMBER = re.compile(r"[0-9]+")
_DEVICE = re.compile(r"[0-9]+:[0-9]+")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")  # the kernel escapes those in names


def decode_field(raw: str) -> str | None:
    """Decode the four escapes the kernel documents; anything else is rejected."""
    if _ENCODED.fullmatch(raw) is None:
        return None
    return _ESCAPE.sub(lambda found: _ESCAPES[found[1]], raw)


def decode_mount(line: str) -> GuestMount | None:
    """Decode one table line into mount point, source and root, if well formed."""
    fields = line.split(" ")
    if _CONTROL.search(line) or "" in fields or "-" not in fields[_FIXED_FIELDS:]:
        return None
    end = fields.index("-", _FIXED_FIELDS)
    if len(fields) != end + _TAIL_FIELDS:
        return None
    if any(_NUMBER.fullmatch(number) is None for number in fields[:2]):
        return None
    if _DEVICE.fullmatch(fields[2]) is None:
        return None
    root, point = decode_field(fields[3]), decode_field(fields[4])
    # The kernel also escapes "#" in a source; a literal backslash is always \134.
    source = decode_field(fields[end + 2].replace("\\043", "#"))
    if root is None or source is None or point is None or not is_canonical_path(point):
        return None
    return GuestMount(path=PurePosixPath(point), source=source, root=root)


def observe_mount(table: str, mount_path: str) -> LookupResult[GuestMount]:
    """Scan the table once for exactly one row at exactly the requested path.

    The path is compared as spelled, never normalised, and one bad row makes the
    whole table untrustworthy. The caller's path must satisfy
    ``is_requestable_mount_path``: a U+FFFD in it could equal a replaced byte.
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
