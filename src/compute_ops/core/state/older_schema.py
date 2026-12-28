#!/usr/bin/env python3
# Import the advice given wherever state with an older schema is refused.
"""This release upgrades no older state; the operator must check before replacing."""

from typing import Final

OLDER_SCHEMA_ADVICE: Final = (
    "Check on the provider's website that nothing recorded in this state still "
    "exists or bills, then use a new state directory, or keep using the release "
    "that wrote this one"
)
