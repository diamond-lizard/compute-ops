#!/usr/bin/env python3
# Copy archived rows in parent-first order, removing children first.
"""One matched pair of fixed statements for each kind of lifecycle evidence."""

from typing import Final

# Unlike the other rows, attempts include generated reverse references which
# SQLite computes on insert. Never try to copy those two values explicitly.
TRANSFER_GROUPS: Final[tuple[tuple[str, str], ...]] = (
    (
        "INSERT INTO history_rental SELECT * FROM rental WHERE op_id = ?",
        "DELETE FROM rental WHERE op_id = ?",
    ),
    (
        (
            "INSERT INTO history_attempt SELECT attempt_id, op_id, provider, kind, "
            "label, status, created_at, changed_at, handle, currency, candidate_id, "
            "result_id, gone_at, outcome_code FROM attempt WHERE op_id = ?"
        ),
        "DELETE FROM attempt WHERE op_id = ?",
    ),
    (
        (
            "INSERT INTO history_volume_terms SELECT * FROM volume_terms "
            "WHERE attempt_id IN (SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
        (
            "DELETE FROM volume_terms WHERE attempt_id IN "
            "(SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
    ),
    (
        (
            "INSERT INTO history_instance_terms SELECT * FROM instance_terms "
            "WHERE attempt_id IN (SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
        (
            "DELETE FROM instance_terms WHERE attempt_id IN "
            "(SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
    ),
    (
        (
            "INSERT INTO history_readiness SELECT * FROM readiness "
            "WHERE attempt_id IN (SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
        (
            "DELETE FROM readiness WHERE attempt_id IN "
            "(SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
    ),
    (
        (
            "INSERT INTO history_instance_sighting SELECT * FROM instance_sighting "
            "WHERE attempt_id IN (SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
        (
            "DELETE FROM instance_sighting WHERE attempt_id IN "
            "(SELECT attempt_id FROM attempt WHERE op_id = ?)"
        ),
    ),
    (
        "INSERT INTO history_deletion SELECT * FROM deletion WHERE op_id = ?",
        "DELETE FROM deletion WHERE op_id = ?",
    ),
    (
        (
            "INSERT INTO history_delete_try SELECT * FROM delete_try "
            "WHERE delete_id IN (SELECT delete_id FROM deletion WHERE op_id = ?)"
        ),
        (
            "DELETE FROM delete_try WHERE delete_id IN "
            "(SELECT delete_id FROM deletion WHERE op_id = ?)"
        ),
    ),
)
