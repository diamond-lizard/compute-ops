#!/usr/bin/env python3
# Judge how a guest path is spelled and whether a mount at it can be asked for.
"""Predicates shared by the guest mount table parser and the mount path inputs."""

from pathlib import PurePosixPath


def is_canonical_path(path: str) -> bool:
    """Return whether ``path`` is an absolute path with no alias spelling.

    The text is judged as spelled and never normalised: a trailing slash, a
    repeated or doubled leading slash, ``.`` or ``..`` segments and NUL all make
    it non-canonical. Characters such as tab or newline stay valid, because a
    kernel mount table decodes them into a path.
    """
    if not path.startswith("/") or path.startswith("//") or "\x00" in path:
        return False
    pure = PurePosixPath(path)
    return str(pure) == path and ".." not in pure.parts


def is_requestable_mount_path(path: str) -> bool:
    """Return whether the user may ask to have storage mounted at ``path``.

    It must be canonical and hold no U+FFFD. Output read from the guest shows
    each invalid byte as that character, so a requested path holding it could
    match a mount point which is really a different one.
    """
    return is_canonical_path(path) and "\ufffd" not in path
