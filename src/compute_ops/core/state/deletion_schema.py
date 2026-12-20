#!/usr/bin/env python3
# Include exact deletion targets and consumed tries in the private state catalog.
"""A delete instruction survives loss of the associated resource record."""

from typing import Final

DELETION_SCHEMA: Final = (
    """CREATE TABLE deletion (
        delete_id TEXT NOT NULL PRIMARY KEY,
        op_id TEXT NOT NULL,
        provider TEXT NOT NULL,
        kind TEXT NOT NULL CHECK (kind IN ('instance', 'volume')),
        native_id TEXT NOT NULL CHECK (native_id <> ''),
        authority TEXT NOT NULL CHECK (authority IN ('explicit', 'failed_rental')),
        authorized_at INTEGER NOT NULL CHECK (authorized_at >= 0),
        authorization_installation TEXT NOT NULL,
        authorized_revision INTEGER NOT NULL CHECK (authorized_revision > 0),
        max_tries INTEGER NOT NULL CHECK (max_tries > 0),
        wait_s INTEGER NOT NULL CHECK (wait_s >= 0),
        outcome TEXT NOT NULL CHECK (outcome IN (
            'pending', 'exhausted', 'deleted', 'gone', 'forgotten'
        )),
        changed_at INTEGER NOT NULL CHECK (changed_at >= 0),
        retired_at INTEGER CHECK (retired_at >= 0),
        resolved_at INTEGER CHECK (resolved_at >= 0),
        CHECK (outcome NOT IN ('deleted', 'forgotten') OR resolved_at IS NOT NULL),
        UNIQUE (op_id, kind),
        FOREIGN KEY (op_id, provider) REFERENCES operation(op_id, provider)
    ) STRICT""",
    """CREATE UNIQUE INDEX pending_delete ON deletion(provider, kind, native_id)
        WHERE outcome = 'pending' AND retired_at IS NULL AND resolved_at IS NULL""",
    "CREATE INDEX deletion_target ON deletion(provider, kind, native_id, outcome)",
    "CREATE INDEX deletion_status ON deletion(outcome, retired_at, resolved_at)",
    """CREATE TABLE delete_try (
        delete_id TEXT NOT NULL REFERENCES deletion(delete_id),
        ordinal INTEGER NOT NULL CHECK (ordinal > 0),
        charged_at INTEGER NOT NULL CHECK (charged_at >= 0),
        charged_revision INTEGER NOT NULL CHECK (charged_revision > 0),
        outcome TEXT NOT NULL CHECK (outcome IN (
            'in_flight', 'confirmed', 'refused', 'uncertain'
        )),
        observed_at INTEGER CHECK (observed_at >= 0),
        reason_code TEXT CHECK (reason_code IN (
            'deleted', 'not_found', 'refused', 'in_use', 'unknown', 'interrupted'
        )),
        effect_resolved_at INTEGER CHECK (effect_resolved_at >= 0),
        CHECK ((outcome = 'in_flight') = (observed_at IS NULL)),
        CHECK ((outcome = 'in_flight') = (reason_code IS NULL)),
        CHECK (outcome NOT IN ('confirmed', 'refused')
            OR effect_resolved_at IS NOT NULL),
        UNIQUE (delete_id, charged_revision),
        PRIMARY KEY (delete_id, ordinal)
    ) STRICT""",
    """CREATE UNIQUE INDEX one_flight ON delete_try(delete_id)
        WHERE outcome = 'in_flight'""",
    """CREATE TRIGGER guard_debit BEFORE INSERT ON delete_try
    WHEN NEW.outcome <> 'in_flight' OR NEW.effect_resolved_at IS NOT NULL
      OR NOT EXISTS (
        SELECT 1 FROM deletion d JOIN installation i
            ON d.authorization_installation = i.installation_id
        WHERE d.delete_id = NEW.delete_id AND d.outcome = 'pending'
          AND d.retired_at IS NULL AND d.resolved_at IS NULL
          AND d.authorized_revision < i.revision AND NEW.charged_revision = i.revision
          AND NEW.ordinal <= d.max_tries
          AND NEW.ordinal = 1 + (
              SELECT count(*) FROM delete_try WHERE delete_id = NEW.delete_id
          )
    )
    BEGIN SELECT RAISE(ABORT, 'invalid deletion debit'); END""",
    """CREATE TRIGGER retain_debit BEFORE DELETE ON delete_try
    WHEN EXISTS (SELECT 1 FROM deletion WHERE delete_id = OLD.delete_id
                 AND resolved_at IS NULL AND retired_at IS NULL)
    BEGIN SELECT RAISE(ABORT, 'cannot refund deletion debit'); END""",
    """CREATE TRIGGER freeze_result BEFORE UPDATE OF outcome, observed_at, reason_code
    ON delete_try WHEN OLD.outcome <> 'in_flight'
    BEGIN SELECT RAISE(ABORT, 'cannot rewrite deletion result'); END""",
    """CREATE TRIGGER freeze_debit BEFORE UPDATE OF
        delete_id, ordinal, charged_at, charged_revision ON delete_try
    BEGIN SELECT RAISE(ABORT, 'cannot reassign a deletion debit'); END""",
    """CREATE TRIGGER preserve_delete_budget BEFORE UPDATE OF
        delete_id, op_id, provider, kind, native_id, authority, authorized_at,
        authorization_installation, authorized_revision, max_tries, wait_s ON deletion
    BEGIN SELECT RAISE(ABORT, 'cannot change deletion authority'); END""",
)
