#!/usr/bin/env python3
# Read which IDs the loosely shaped values of Vast's two listings name.
"""An ID counts only as a whole value, never as a part of one."""

import re
from collections.abc import Mapping
from decimal import Decimal
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.providers.vast.vast_payloads import Record

_DECIMAL: Final = re.compile(r"[1-9][0-9]{0,18}")


def whole_id(value: object) -> int | None:
    """Return the positive ID a number or its exact decimal text spells."""
    if type(value) is int:
        return value if value > 0 else None
    if isinstance(value, str) and _DECIMAL.fullmatch(value):
        return int(value)
    return None


def _leaves(value: object) -> Iterator[object]:
    """Yield every single value and key at any depth."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, Mapping):
            pending.extend((*item.keys(), *item.values()))
        elif isinstance(item, list):
            pending.extend(item)
        else:
            yield item


def _is_volume(value: object, volume: int) -> bool:
    """Tell whether one value names the volume: its ID or its ``V.<id>`` name."""
    if isinstance(value, (float, Decimal)):
        return value == volume
    return whole_id(value) == volume or value == f"V.{volume}"


def _identified(entry: object) -> bool:
    """Tell whether an entry plainly says which volume it means."""
    if isinstance(entry, Mapping):
        ids = [entry[key] for key in ("id", "volume_id") if key in entry]
        return bool(ids) and all(type(one) is int and one > 0 for one in ids)
    if isinstance(entry, str):
        return _DECIMAL.fullmatch(entry.removeprefix("V.")) is not None
    return whole_id(entry) is not None


def plain_volume_info(row: Record) -> bool:
    """Tell whether a row plainly says which volumes it has, if any.

    A missing field is unreadable; null, "", [] and {} say no volume.
    """
    if "volume_info" not in row:
        return False
    info = row["volume_info"]
    if info in (None, "", [], {}):
        return True
    if not isinstance(info, (Mapping, list)):
        return False
    return all(map(_identified, info if isinstance(info, list) else [info]))


def mentions_volume(row: Record, volume: int) -> bool | None:
    """Tell whether a row's ``volume_info`` names the volume; None if unreadable."""
    info = row.get("volume_info")
    if any(_is_volume(leaf, volume) for leaf in _leaves(info)):
        return True
    return False if plain_volume_info(row) else None


def entry_instances(entries: object, listed: set[int]) -> set[int]:
    """Return the instances the volume row's own entries can be read to name."""
    found: set[int] = set()
    for entry in entries if isinstance(entries, list) else ():
        own = entry.get("instance_id") if isinstance(entry, Mapping) else entry
        if (number := whole_id(own)) is not None:
            found.add(number)
        found |= listed.intersection(map(whole_id, _leaves(entry)))
    return found
