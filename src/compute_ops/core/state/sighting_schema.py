#!/usr/bin/env python3
# Install the record of instances the provider has shown in the state catalog.
"""One immutable row per seen instance attempt; no row means never seen."""

from typing import Final

SIGHTING_SCHEMA: Final = (
    """CREATE TABLE instance_sighting (
        attempt_id TEXT NOT NULL PRIMARY KEY REFERENCES instance_terms(attempt_id),
        seen_at INTEGER NOT NULL CHECK (seen_at >= 0)
    ) STRICT""",
    """CREATE TRIGGER preserve_sighting BEFORE UPDATE ON instance_sighting
    BEGIN SELECT RAISE(ABORT, 'cannot rewrite a sighting'); END""",
)
