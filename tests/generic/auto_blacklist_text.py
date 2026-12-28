#!/usr/bin/env python3
# Imported by the automatic blacklist tests: the lines a rental is expected to say.
"""All of them name Vast machine 20, the machine of the scripted offer."""

from typing import Final

_RUN: Final = "run `compute-ops blacklist {} --provider vast 20` with the same "
_HINT: Final = "--config-file, if you used one."
ADD: Final = _RUN.format("add") + _HINT
REMOVE: Final = _RUN.format("remove") + _HINT
OPTION: Final = f"If you want later rentals to avoid vast machine 20, {ADD}"
FAILED_REASON: Final = "the provider reported that startup failed"
LIMIT_REASON: Final = "startup did not finish within the 600s limit"


def added_line(reason: str) -> str:
    """Return the line which says that machine 20 was listed."""
    said = f"vast machine 20 was added to the blacklist: {reason}."
    return f"{said} To remove the entry, {REMOVE}"
