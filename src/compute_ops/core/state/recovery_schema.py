#!/usr/bin/env python3
# Include the installation-specific recovery gate and resolution evidence.
"""Recovery survives restarts and records facts independently of live resources."""

from typing import Final

RECOVERY_SCHEMA: Final = (
    """CREATE TABLE restoration (
        installation_id TEXT NOT NULL PRIMARY KEY,
        snapshot_id TEXT NOT NULL CHECK (snapshot_id <> ''),
        installed_at INTEGER NOT NULL CHECK (installed_at >= 0),
        inspection_gap TEXT CHECK (inspection_gap <> ''),
        progress_loss_ack_at INTEGER CHECK (progress_loss_ack_at >= 0),
        completed_at INTEGER CHECK (completed_at >= 0),
        findings_ack_at INTEGER CHECK (findings_ack_at >= 0),
        CHECK (findings_ack_at IS NULL OR completed_at IS NOT NULL)
    ) STRICT""",
    """CREATE VIEW pending_recovery AS
        SELECT r.* FROM restoration r JOIN installation USING (installation_id)
        WHERE r.completed_at IS NULL""",
    """CREATE TABLE account_change (
        installation_id TEXT NOT NULL REFERENCES restoration(installation_id),
        provider TEXT NOT NULL,
        old_account TEXT NOT NULL CHECK (old_account <> ''),
        incoming_account TEXT NOT NULL CHECK (incoming_account <> old_account),
        acknowledged_at INTEGER NOT NULL CHECK (acknowledged_at >= 0),
        PRIMARY KEY (installation_id, provider),
        FOREIGN KEY (provider, incoming_account)
            REFERENCES binding(provider, account_id)
    ) STRICT""",
    """CREATE TABLE restoration_action (
        installation_id TEXT NOT NULL REFERENCES restoration(installation_id),
        revision INTEGER NOT NULL CHECK (revision > 1),
        action TEXT NOT NULL CHECK (action IN (
            'adopt', 'retain', 'pin', 'forget', 'release', 'authorize',
            'reauthorize', 'charge', 'outcome', 'dispose'
        )),
        provider TEXT NOT NULL REFERENCES binding(provider),
        kind TEXT NOT NULL CHECK (kind IN ('volume', 'instance')),
        native_id TEXT CHECK (native_id <> ''),
        attempt_id TEXT CHECK (attempt_id <> ''),
        op_id TEXT CHECK (op_id <> ''),
        at INTEGER NOT NULL CHECK (at >= 0),
        PRIMARY KEY (installation_id, revision),
        CHECK (native_id IS NOT NULL OR attempt_id IS NOT NULL OR op_id IS NOT NULL)
    ) STRICT""",
    """CREATE TABLE retired_pin_write (
        installation_id TEXT NOT NULL REFERENCES restoration(installation_id),
        slot INTEGER NOT NULL REFERENCES pin_slot(slot),
        source TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        expected_fingerprint TEXT,
        attempt_id TEXT,
        started_at INTEGER NOT NULL,
        origin_installation TEXT NOT NULL,
        started_revision INTEGER NOT NULL,
        PRIMARY KEY (installation_id, slot)
    ) STRICT""",
    """CREATE TRIGGER retain_restoration BEFORE DELETE ON restoration
    BEGIN SELECT RAISE(ABORT, 'cannot erase recovery state'); END""",
    """CREATE TRIGGER freeze_old_attempt BEFORE UPDATE OF status ON attempt
    WHEN EXISTS (SELECT 1 FROM operation o JOIN installation i
        ON o.origin_installation <> i.installation_id WHERE o.op_id = OLD.op_id)
    AND NOT (OLD.status IN ('unconfirmed', 'unclear')
        AND EXISTS (SELECT 1 FROM pending_recovery)
        AND ((NEW.status = 'released' AND EXISTS (
            SELECT 1 FROM attempt_release WHERE attempt_id = OLD.attempt_id
        )) OR (NEW.status = 'confirmed' AND EXISTS (
            SELECT 1 FROM resource WHERE attempt_id = OLD.attempt_id
            AND provenance = 'restored' AND native_id = NEW.result_id
        ))))
    BEGIN SELECT RAISE(ABORT, 'historical attempt is not dispatchable'); END""",
    """CREATE TRIGGER block_rental BEFORE INSERT ON operation
    WHEN NEW.purpose = 'rental' AND EXISTS (SELECT 1 FROM pending_recovery)
    BEGIN SELECT RAISE(ABORT, 'restore recovery active'); END""",
    """CREATE TRIGGER block_dispatch BEFORE INSERT ON attempt
    WHEN EXISTS (SELECT 1 FROM pending_recovery) OR NOT EXISTS (
        SELECT 1 FROM operation o JOIN installation i
        ON o.origin_installation = i.installation_id WHERE o.op_id = NEW.op_id
    )
    BEGIN SELECT RAISE(ABORT, 'no current dispatch authority'); END""",
)
