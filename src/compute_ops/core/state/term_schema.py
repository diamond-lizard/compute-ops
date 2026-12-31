#!/usr/bin/env python3
# Install the two sets of accepted commercial terms in the state catalog.
"""Preserve exact monetary text, explicit applicability and actual attachments."""

from typing import Final

TERM_SCHEMA: Final = (
    """CREATE TABLE instance_terms (
        attempt_id TEXT NOT NULL PRIMARY KEY,
        kind TEXT NOT NULL DEFAULT 'instance' CHECK (kind = 'instance'),
        disk_gb INTEGER NOT NULL CHECK (disk_gb > 0),
        hourly_rate TEXT NOT NULL CHECK (hourly_rate <> ''),
        inbound_mode TEXT NOT NULL CHECK (
            inbound_mode IN ('published', 'not_applicable')
        ),
        inbound_rate TEXT CHECK (inbound_rate <> ''),
        inbound_unit TEXT CHECK (inbound_unit <> ''),
        outbound_mode TEXT NOT NULL CHECK (
            outbound_mode IN ('published', 'not_applicable')
        ),
        outbound_rate TEXT CHECK (outbound_rate <> ''),
        outbound_unit TEXT CHECK (outbound_unit <> ''),
        attached_volume_id TEXT CHECK (attached_volume_id <> ''),
        fresh_attempt_id TEXT REFERENCES volume_terms(attempt_id),
        CHECK (fresh_attempt_id IS NULL OR attached_volume_id IS NOT NULL),
        CHECK ((inbound_mode = 'published') = (inbound_rate IS NOT NULL)),
        CHECK ((inbound_mode = 'published') = (inbound_unit IS NOT NULL)),
        CHECK ((outbound_mode = 'published') = (outbound_rate IS NOT NULL)),
        CHECK ((outbound_mode = 'published') = (outbound_unit IS NOT NULL)),
        FOREIGN KEY (attempt_id, kind) REFERENCES attempt(attempt_id, kind)
    ) STRICT""",
    "CREATE INDEX attached_attempt ON instance_terms(fresh_attempt_id)",
    """CREATE TABLE volume_terms (
        attempt_id TEXT NOT NULL PRIMARY KEY,
        kind TEXT NOT NULL DEFAULT 'volume' CHECK (kind = 'volume'),
        requested_gb INTEGER NOT NULL CHECK (requested_gb > 0),
        price_per_gb_month TEXT NOT NULL CHECK (price_per_gb_month <> ''),
        quoted_hourly TEXT CHECK (quoted_hourly <> ''),
        machine_id INTEGER NOT NULL CHECK (machine_id > 0),
        named_id TEXT CHECK (named_id <> ''),
        FOREIGN KEY (attempt_id, kind) REFERENCES attempt(attempt_id, kind)
    ) STRICT""",
)
