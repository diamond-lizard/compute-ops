#!/usr/bin/env python3
# Imported wherever advice concerns an instance whose saved records disagree.
"""Name no command: each one would fail on the same record."""

from typing import Final

_UNFIT: Final = "Its saved records do not fit together, so compute-ops can neither"
_CONSOLE: Final = "Destroy it in the Vast console if it is not needed."
CANNOT_KEEP: Final = f"{_UNFIT} destroy nor keep it. {_CONSOLE}"
CANNOT_FORGET: Final = f"{_UNFIT} destroy nor forget it. {_CONSOLE}"
