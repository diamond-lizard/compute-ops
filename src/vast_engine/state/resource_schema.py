#!/usr/bin/env python3
# Install managed resource identities and instance-only pin reservations.
"""Keep creation evidence independent of local resource and pin lifetimes."""

from typing import Final

RESOURCE_SCHEMA: Final = (
    """CREATE TABLE pin_slot (
        slot INTEGER PRIMARY KEY CHECK (slot > 0),
        provider TEXT NOT NULL REFERENCES binding(provider),
        instance_id TEXT NOT NULL CHECK (instance_id <> ''),
        state TEXT NOT NULL CHECK (state IN ('active', 'removing', 'retired')),
        allocated_at INTEGER NOT NULL CHECK (allocated_at >= 0),
        UNIQUE (slot, provider, instance_id)
    ) STRICT""",
    """CREATE UNIQUE INDEX reserved_instance ON pin_slot(provider, instance_id)
        WHERE state <> 'retired'""",
    "CREATE INDEX slot_state ON pin_slot(state, slot)",
    "CREATE INDEX slot_provider ON pin_slot(provider)",
    """CREATE TRIGGER retain_slot BEFORE DELETE ON pin_slot
    BEGIN SELECT RAISE(ABORT, 'cannot recycle a pin slot'); END""",
    """CREATE TRIGGER preserve_slot BEFORE UPDATE ON pin_slot
    WHEN NEW.slot <> OLD.slot OR NEW.instance_id <> OLD.instance_id
        OR NEW.provider <> OLD.provider OR NEW.allocated_at <> OLD.allocated_at
        OR NOT ((OLD.state = 'active' AND NEW.state = 'removing')
             OR (OLD.state = 'removing' AND NEW.state = 'retired'))
    BEGIN SELECT RAISE(ABORT, 'invalid pin slot transition'); END""",
    """CREATE TABLE resource (
        provider TEXT NOT NULL REFERENCES binding(provider),
        kind TEXT NOT NULL CHECK (kind IN ('instance', 'volume')),
        native_id TEXT NOT NULL CHECK (native_id <> ''),
        label TEXT NOT NULL CHECK (label <> ''),
        provenance TEXT NOT NULL CHECK (provenance IN (
            'rental', 'recovered', 'manual', 'restored'
        )),
        recorded_at INTEGER NOT NULL CHECK (recorded_at >= 0),
        attempt_id TEXT UNIQUE,
        slot INTEGER UNIQUE,
        PRIMARY KEY (provider, kind, native_id),
        CHECK ((kind = 'instance') = (slot IS NOT NULL)),
        CHECK ((provenance = 'manual') = (attempt_id IS NULL)),
        FOREIGN KEY (slot, provider, native_id)
            REFERENCES pin_slot(slot, provider, instance_id),
        FOREIGN KEY (attempt_id, provider, kind, native_id)
            REFERENCES attempt(attempt_id, provider, kind, result_id)
            DEFERRABLE INITIALLY DEFERRED
    ) STRICT""",
    """CREATE TRIGGER require_matching_label BEFORE INSERT ON resource
    WHEN NEW.attempt_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM attempt WHERE attempt_id = NEW.attempt_id AND label = NEW.label
    )
    BEGIN SELECT RAISE(ABORT, 'mismatched creation label'); END""",
    """CREATE TRIGGER require_active_slot BEFORE INSERT ON resource
    WHEN NEW.slot IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM pin_slot WHERE slot = NEW.slot AND state = 'active'
    )
    BEGIN SELECT RAISE(ABORT, 'inactive pin slot'); END""",
    """CREATE TRIGGER prevent_live_retirement BEFORE UPDATE ON pin_slot
    WHEN EXISTS (SELECT 1 FROM resource WHERE slot = OLD.slot)
    BEGIN SELECT RAISE(ABORT, 'remove the recorded instance first'); END""",
    """CREATE TABLE readiness (
        attempt_id TEXT NOT NULL PRIMARY KEY REFERENCES instance_terms(attempt_id),
        bootstrap_started_at INTEGER CHECK (bootstrap_started_at >= 0),
        evidence_revision INTEGER CHECK (evidence_revision > 0),
        ssh_at INTEGER CHECK (ssh_at >= 0),
        bootstrap_endpoint TEXT CHECK (bootstrap_endpoint <> ''),
        pin_confirmed_at INTEGER CHECK (pin_confirmed_at >= 0),
        bootstrap_fingerprint TEXT CHECK (bootstrap_fingerprint <> ''),
        mount_at INTEGER CHECK (mount_at >= 0),
        achieved_level TEXT CHECK (achieved_level IN ('attachment_mount', 'exact')),
        completed_at INTEGER CHECK (completed_at >= 0),
        CHECK ((bootstrap_started_at IS NULL) = (bootstrap_endpoint IS NULL)),
        CHECK ((ssh_at IS NULL AND pin_confirmed_at IS NULL)
            OR bootstrap_started_at IS NOT NULL),
        CHECK ((pin_confirmed_at IS NULL) = (evidence_revision IS NULL)),
        CHECK ((pin_confirmed_at IS NULL) = (bootstrap_fingerprint IS NULL)),
        CHECK ((mount_at IS NULL) = (achieved_level IS NULL)),
        CHECK ((mount_at IS NULL AND completed_at IS NULL)
            OR (ssh_at IS NOT NULL AND pin_confirmed_at IS NOT NULL))
    ) STRICT""",
)
