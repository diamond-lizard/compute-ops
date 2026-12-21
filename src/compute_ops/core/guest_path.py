#!/usr/bin/env python3
# Say whether a guest path is spelled exactly one canonical POSIX way.
"""One predicate shared by the guest mount table parser and the mount path inputs."""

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
