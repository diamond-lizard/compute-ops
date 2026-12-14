#!/usr/bin/env python3
# Include pin provenance and guarded readiness facts in the state catalog.
"""A pending write is evidence of intent, never proof that a pin exists."""

from typing import Final

PIN_SCHEMA: Final = (
    """CREATE TABLE pin_write (
        slot INTEGER PRIMARY KEY REFERENCES pin_slot(slot),
        source TEXT NOT NULL CHECK (source IN ('bootstrap', 'independent')),
        endpoint TEXT NOT NULL CHECK (endpoint <> ''),
        expected_fingerprint TEXT CHECK (expected_fingerprint <> ''),
        attempt_id TEXT UNIQUE REFERENCES instance_terms(attempt_id),
        started_at INTEGER NOT NULL CHECK (started_at >= 0),
        installation_id TEXT NOT NULL,
        started_revision INTEGER NOT NULL CHECK (started_revision > 0),
        CHECK ((source = 'bootstrap') = (attempt_id IS NOT NULL)),
        CHECK ((source = 'independent') = (expected_fingerprint IS NOT NULL))
    ) STRICT""",
    """CREATE TABLE host_key (
        slot INTEGER PRIMARY KEY REFERENCES pin_slot(slot),
        endpoint TEXT NOT NULL CHECK (endpoint <> ''),
        fingerprint TEXT NOT NULL CHECK (fingerprint <> ''),
        source TEXT NOT NULL CHECK (source IN ('bootstrap', 'independent')),
        recorded_at INTEGER NOT NULL CHECK (recorded_at >= 0),
        recorded_installation TEXT NOT NULL,
        started_revision INTEGER NOT NULL CHECK (started_revision > 0)
    ) STRICT""",
    """CREATE TRIGGER require_bootstrap BEFORE UPDATE OF ssh_at, pin_confirmed_at
    ON readiness WHEN NOT EXISTS (
        SELECT 1 FROM pin_write p JOIN resource r USING (slot)
        JOIN installation i ON p.installation_id = i.installation_id
        WHERE p.attempt_id = NEW.attempt_id AND r.attempt_id = NEW.attempt_id
          AND p.endpoint = NEW.bootstrap_endpoint AND p.source = 'bootstrap'
          AND p.started_revision < i.revision
    )
    BEGIN SELECT RAISE(ABORT, 'missing original pin intent'); END""",
    """CREATE TRIGGER preserve_bootstrap BEFORE UPDATE ON readiness
    WHEN (OLD.bootstrap_started_at IS NOT NULL AND (
        NEW.bootstrap_started_at IS NOT OLD.bootstrap_started_at OR
        NEW.bootstrap_endpoint IS NOT OLD.bootstrap_endpoint))
      OR (OLD.ssh_at IS NOT NULL AND NEW.ssh_at IS NOT OLD.ssh_at)
      OR (OLD.pin_confirmed_at IS NOT NULL AND (
        NEW.pin_confirmed_at IS NOT OLD.pin_confirmed_at OR
        NEW.bootstrap_fingerprint IS NOT OLD.bootstrap_fingerprint))
      OR (OLD.mount_at IS NOT NULL AND (
        NEW.mount_at IS NOT OLD.mount_at OR
        NEW.achieved_level IS NOT OLD.achieved_level))
      OR OLD.completed_at IS NOT NULL
    BEGIN SELECT RAISE(ABORT, 'cannot rewrite readiness evidence'); END""",
    """CREATE TRIGGER validate_mount BEFORE UPDATE OF mount_at, completed_at
    ON readiness WHEN NOT EXISTS (
        SELECT 1 FROM instance_terms t JOIN attempt a USING (attempt_id)
        JOIN rental r USING (op_id) WHERE t.attempt_id = NEW.attempt_id AND (
            (r.attachment = 'none' AND NEW.mount_at IS NULL)
            OR (r.attachment <> 'none' AND NEW.mount_at IS NOT NULL AND
                NEW.achieved_level IN ('exact', r.required_level))
        )
    )
    BEGIN SELECT RAISE(ABORT, 'missing or insufficient mount'); END""",
    """CREATE TRIGGER preserve_attachment BEFORE UPDATE OF
        attached_volume_id, fresh_attempt_id ON instance_terms
    BEGIN SELECT RAISE(ABORT, 'cannot replace the accepted attachment'); END""",
    """CREATE TRIGGER preserve_mount BEFORE UPDATE OF
        attachment, existing_volume_id, mount_path, required_level ON rental
    BEGIN SELECT RAISE(ABORT, 'cannot replace the promised mount'); END""",
)
