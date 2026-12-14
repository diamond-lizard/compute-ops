#!/usr/bin/env python3
# Install operation and attachment invariants with the state catalog.
"""Store the durable boundaries and cleanup obligations of a rental."""

from typing import Final

RENTAL_SCHEMA: Final = (
    """CREATE TABLE operation (
        op_id TEXT NOT NULL PRIMARY KEY,
        provider TEXT NOT NULL REFERENCES binding(provider),
        origin_installation TEXT NOT NULL,
        purpose TEXT NOT NULL CHECK (purpose IN ('rental', 'destruction')),
        stage TEXT NOT NULL CHECK (stage IN (
            'volume_create', 'instance_create', 'lookup', 'retry_wait',
            'ssh', 'mount', 'cleanup_instance', 'cleanup_volume',
            'deletion', 'settlement', 'completion'
        )),
        disposition TEXT NOT NULL CHECK (disposition IN (
            'open', 'unresolved', 'successful', 'failed', 'retired'
        )),
        started_at INTEGER NOT NULL CHECK (started_at >= 0),
        changed_at INTEGER NOT NULL CHECK (changed_at >= 0),
        ended_at INTEGER CHECK (ended_at >= 0),
        UNIQUE (op_id, provider)
    ) STRICT""",
    "CREATE INDEX pending_operation ON operation(disposition, op_id)",
    "CREATE INDEX provider_operation ON operation(provider)",
    """CREATE TABLE rental (
        op_id TEXT NOT NULL PRIMARY KEY REFERENCES operation(op_id),
        label_prefix TEXT NOT NULL CHECK (
            length(label_prefix) BETWEEN 1 AND 31
            AND label_prefix NOT GLOB '*[^A-Za-z0-9_]*'
        ),
        attachment TEXT NOT NULL CHECK (attachment IN ('none', 'existing', 'fresh')),
        existing_volume_id TEXT CHECK (existing_volume_id <> ''),
        mount_path TEXT CHECK (substr(mount_path, 1, 1) = '/'),
        required_level TEXT CHECK (required_level IN ('attachment_mount', 'exact')),
        mount_timeout_s INTEGER CHECK (mount_timeout_s > 0),
        readiness_timeout_s INTEGER NOT NULL CHECK (readiness_timeout_s > 0),
        cleanup_limit INTEGER NOT NULL CHECK (cleanup_limit > 0),
        cleanup_wait_s INTEGER NOT NULL CHECK (cleanup_wait_s >= 0),
        create_limit INTEGER NOT NULL CHECK (create_limit > 0),
        retry_attempt_id TEXT,
        cleanup_policy TEXT NOT NULL CHECK (cleanup_policy IN (
            'eligible', 'required', 'settled', 'retired'
        )),
        volume_cleanup TEXT NOT NULL CHECK (volume_cleanup IN (
            'none', 'conditional', 'required', 'settled', 'retired'
        )),
        retained_at INTEGER CHECK (retained_at >= 0),
        CHECK ((attachment = 'existing') = (existing_volume_id IS NOT NULL)),
        CHECK ((attachment = 'fresh') = (volume_cleanup <> 'none')),
        CHECK ((attachment = 'none') = (mount_path IS NULL)),
        CHECK ((attachment = 'none') = (required_level IS NULL)),
        CHECK ((attachment = 'none') = (mount_timeout_s IS NULL))
    ) STRICT""",
)
