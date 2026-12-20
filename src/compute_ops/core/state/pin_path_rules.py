#!/usr/bin/env python3
# Refuse known-hosts paths that ssh would split or expand before using them.
"""ssh reads the known-hosts option as words and expands tokens inside it."""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from compute_ops.core.state.schema import StateError

UNSAFE: Final = frozenset("\"'\\%$")


def require_plain_path(path: str, error: type[StateError]) -> None:
    """Raise ``error`` unless ssh would take the path literally.

    Whitespace splits the option value, quotes and a backslash are interpreted,
    and ``%`` and ``$`` start token or variable expansion; nothing is escaped,
    so any of them, or an unprintable character, is refused.
    """
    for character in path:
        if character.isspace() or character in UNSAFE or not character.isprintable():
            message = (
                f"The known-hosts directory path {path!r} holds whitespace, a quote, "
                "a backslash, % or $, or an unprintable character, which ssh would "
                "split or expand; choose a different state root"
            )
            raise error(message)
