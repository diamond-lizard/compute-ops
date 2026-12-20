#!/usr/bin/env python3
# Provide the synthetic step and evidence readers for migration workflow tests.
"""Exercise a real catalog change without registering a production upgrade."""

from typing import TYPE_CHECKING

from migration_atomic_support import adding_extra, step_for

from compute_ops.core.state.migration import Recipe

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable


def recipe(apply: Callable[[sqlite3.Connection], None] = adding_extra) -> Recipe:
    """Build the synthetic schema pair; the production registry stays unchanged."""
    return Recipe(step_for(apply), "Create and populate the extra table")
