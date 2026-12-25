#!/usr/bin/env python3
# Imported by the adoption obstacle check and its wording: what is in the way.
"""Plain values; they grant nothing and only choose which next steps are offered."""

from enum import Enum, auto
from typing import NamedTuple


class Why(Enum):
    """Why ``adopt --instance`` would be refused for a listed instance now."""

    RECORDED = auto()
    LISTED = auto()
    RELABELLED = auto()
    ATTEMPT = auto()
    DELETING = auto()
    DAMAGED = auto()  # its saved records disagree, so it cannot be destroyed either


class Obstacle(NamedTuple):
    """The reason and, except for a deletion, the instance or attempt in the way."""

    why: Why
    subject: str = ""
