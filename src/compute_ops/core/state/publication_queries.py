#!/usr/bin/env python3
# Read the entire publication inventory with fixed SQLite statements.
"""Require an explicit query for every table in canonical schema order."""

from typing import Final

from compute_ops.core.state.schema import TABLES

_QUERIES: Final = (
    "SELECT * FROM binding",
    "SELECT * FROM installation",
    "SELECT * FROM operation",
    "SELECT * FROM rental",
    "SELECT * FROM attempt",
    "SELECT * FROM attempt_release",
    "SELECT * FROM instance_terms",
    "SELECT * FROM volume_terms",
    "SELECT * FROM pin_slot",
    "SELECT * FROM resource",
    "SELECT * FROM readiness",
    "SELECT * FROM instance_sighting",
    "SELECT * FROM pin_write",
    "SELECT * FROM host_key",
    "SELECT * FROM deletion",
    "SELECT * FROM delete_try",
    "SELECT * FROM restoration",
    "SELECT * FROM account_change",
    "SELECT * FROM restoration_action",
    "SELECT * FROM retired_pin_write",
    "SELECT * FROM blacklist",
    "SELECT * FROM history_operation",
    "SELECT * FROM history_rental",
    "SELECT * FROM history_attempt",
    "SELECT * FROM history_volume_terms",
    "SELECT * FROM history_instance_terms",
    "SELECT * FROM history_readiness",
    "SELECT * FROM history_instance_sighting",
    "SELECT * FROM history_deletion",
    "SELECT * FROM history_delete_try",
)
_BY_TABLE: Final = {sql.rsplit(" ", 1)[1]: sql for sql in _QUERIES}
SELECTS: Final = tuple((name, _BY_TABLE[name]) for name in TABLES)
