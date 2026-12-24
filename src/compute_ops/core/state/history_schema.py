#!/usr/bin/env python3
# Derive the immutable history catalog from the same typed table declarations.
"""Keep the archived shape and internal foreign keys aligned with live evidence."""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator

_TABLES: Final = (
    "operation",
    "rental",
    "attempt",
    "volume_terms",
    "instance_terms",
    "readiness",
    "instance_sighting",
    "deletion",
    "delete_try",
)


def _definition(table: str, sql: str) -> str:
    """Redirect only internal references. Account bindings remain shared anchors."""
    definition = sql.replace("CREATE TABLE ", "CREATE TABLE history_", 1)
    for target in _TABLES:
        definition = definition.replace(
            f"REFERENCES {target}(",
            f"REFERENCES history_{target}(",
        )
    if table == "operation":
        definition = definition.replace(
            "CREATE TABLE history_operation (",
            "CREATE TABLE history_operation (\n"
            "        archived_at INTEGER NOT NULL CHECK (archived_at >= 0),",
        )
    return definition


def history_schema(catalog: tuple[str, ...]) -> Iterator[str]:
    """Build only from the schema constants, never from a file or user input."""
    definitions = {
        sql.split(maxsplit=3)[2]: sql
        for sql in catalog
        if sql.startswith("CREATE TABLE ")
    }
    for table in _TABLES:
        yield _definition(table, definitions[table])
        for action in ("UPDATE", "DELETE"):
            yield (
                f"CREATE TRIGGER history_{table}_no_{action} "
                f"BEFORE {action} ON history_{table} "
                "BEGIN SELECT RAISE(ABORT, 'immutable history'); END"
            )
    yield "CREATE INDEX archived_attempts ON history_attempt(op_id, kind)"
    # Inserting terms resolves deferred references from the archived attempts.
    yield "CREATE INDEX archived_instance_ref ON history_attempt(instance_ref)"
    yield "CREATE INDEX archived_volume_ref ON history_attempt(volume_ref)"
    yield "CREATE INDEX archived_provider ON history_operation(provider)"
    yield "CREATE INDEX archived_volume ON history_instance_terms(fresh_attempt_id)"
    # Whether an archived attempt is confirmed with an ID is asked directly.
    yield "CREATE INDEX archived_result ON history_attempt(provider, kind, result_id)"
