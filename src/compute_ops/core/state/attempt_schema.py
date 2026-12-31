#!/usr/bin/env python3
# Include creation attempts and permanent release evidence in the state catalog.
"""One possible paid dispatch per identity, independent of the resource record."""

from typing import Final

ATTEMPT_SCHEMA: Final = (
    """CREATE TABLE attempt (
        attempt_id TEXT NOT NULL PRIMARY KEY CHECK (
            length(attempt_id) = 32 AND attempt_id NOT GLOB '*[^0-9a-f]*'
            AND substr(attempt_id, 13, 1) = '4'
            AND substr(attempt_id, 17, 1) IN ('8', '9', 'a', 'b')
        ),
        op_id TEXT NOT NULL REFERENCES rental(op_id),
        provider TEXT NOT NULL,
        kind TEXT NOT NULL CHECK (kind IN ('instance', 'volume')),
        label TEXT NOT NULL CHECK (
            length(label) BETWEEN 10 AND 20
            AND substr(label, -9) = '_' || substr(attempt_id, 25)
            AND label NOT GLOB '*[^A-Za-z0-9_]*'
        ),
        status TEXT NOT NULL CHECK (status IN (
            'unconfirmed', 'unclear', 'confirmed', 'abandoned', 'released'
        )),
        created_at INTEGER NOT NULL CHECK (created_at >= 0),
        changed_at INTEGER NOT NULL CHECK (changed_at >= 0),
        handle TEXT NOT NULL CHECK (handle <> ''),
        currency TEXT NOT NULL CHECK (currency <> ''),
        candidate_id TEXT CHECK (candidate_id <> ''),
        result_id TEXT CHECK (result_id <> ''),
        gone_at INTEGER CHECK (
            gone_at IS NULL OR (gone_at >= 0 AND status = 'confirmed')
        ),
        outcome_code TEXT CHECK (outcome_code IN ('refused', 'rate_limit')),
        instance_ref TEXT AS (CASE WHEN kind = 'instance' THEN attempt_id END)
            REFERENCES instance_terms(attempt_id) DEFERRABLE INITIALLY DEFERRED,
        volume_ref TEXT AS (CASE WHEN kind = 'volume' THEN attempt_id END)
            REFERENCES volume_terms(attempt_id) DEFERRABLE INITIALLY DEFERRED,
        CHECK ((status = 'confirmed') = (result_id IS NOT NULL)),
        CHECK ((status = 'abandoned') = (outcome_code IS NOT NULL)),
        CHECK (candidate_id IS NULL OR status <> 'abandoned'),
        CHECK (candidate_id IS NULL OR result_id IS NULL OR candidate_id = result_id),
        UNIQUE (provider, kind, label),
        UNIQUE (attempt_id, provider, kind, result_id),
        UNIQUE (attempt_id, kind),
        FOREIGN KEY (op_id, provider) REFERENCES operation(op_id, provider)
    ) STRICT""",
    """CREATE UNIQUE INDEX current_attempt ON attempt(op_id, kind)
        WHERE status <> 'abandoned'""",
    "CREATE INDEX required_instance ON attempt(instance_ref)",
    "CREATE INDEX required_volume ON attempt(volume_ref)",
    "CREATE INDEX rental_attempt ON attempt(op_id, kind)",
    "CREATE INDEX unresolved_attempt ON attempt(status, provider, kind)",
    "CREATE INDEX confirmed_result ON attempt(provider, kind, result_id)",
    """CREATE TABLE attempt_release (
        attempt_id TEXT NOT NULL PRIMARY KEY,
        provider TEXT NOT NULL REFERENCES binding(provider),
        kind TEXT NOT NULL CHECK (kind IN ('instance', 'volume')),
        label TEXT NOT NULL,
        released_at INTEGER NOT NULL CHECK (released_at >= 0),
        reason TEXT NOT NULL CHECK (reason IN ('quit', 'retry', 'settlement')),
        candidate_id TEXT CHECK (candidate_id <> ''),
        UNIQUE (provider, kind, label)
    ) STRICT""",
    """CREATE INDEX released_candidate
        ON attempt_release(provider, kind, candidate_id)""",
)
