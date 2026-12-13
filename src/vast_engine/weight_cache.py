"""Confirming a cached copy of some large download is genuinely complete.

Checked freshly, on the instance, every time --- never remembered locally. An
interrupted download leaves files that exist and are the right names, and only
their sizes say otherwise, so presence alone proves nothing.

What counts as complete is the caller's to say: this knows only that a cache is
a directory, and that certain files of certain minimum sizes must be in it. That
keeps it useful for either of two model variants independently, and for whatever
some future adaptation of this project caches instead.
"""

import shlex
from collections.abc import Sequence
from dataclasses import dataclass

from vast_engine.instance_access import Access


@dataclass(frozen=True)
class CachedFile:
    """One file a cache must hold, and the least it can weigh and be whole."""

    relative_path: str
    minimum_bytes: int


def file_check(cache_dir: str, wanted: CachedFile) -> str:
    """Return the test that one cached file is present and not truncated."""
    path = shlex.quote(f"{cache_dir.rstrip('/')}/{wanted.relative_path}")
    size = f"$(stat -c %s {path} 2>/dev/null || echo 0)"
    return f'[ "{size}" -ge {wanted.minimum_bytes} ]'


def validation_command(cache_dir: str, wanted: Sequence[CachedFile]) -> str:
    """Return the one command that checks a whole cache in a single connection."""
    if not wanted:
        return "false"
    return " && ".join(file_check(cache_dir, each) for each in wanted)


def cache_is_complete(
    access: Access,
    cache_dir: str,
    wanted: Sequence[CachedFile],
) -> bool:
    """Return whether the instance itself finds the cache complete.

    A cache asked about with nothing to look for is not complete, and is
    answered here rather than on the instance: connecting to ask a question
    whose answer is already known would be a waste, and letting an empty
    directory pass as a working cache would be worse.
    """
    if not wanted:
        return False
    asked = access.transport.run(access.target, validation_command(cache_dir, wanted))
    return asked.status == 0
