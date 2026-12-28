#!/usr/bin/env python3
# Install the list of machines that must not be rented in the state catalog.
"""One entry per provider and machine; it stays until it is removed."""

from typing import Final

BLACKLIST_SCHEMA: Final = """CREATE TABLE blacklist (
    provider TEXT NOT NULL CHECK (provider <> '' AND instr(provider, ':') = 0),
    machine_id INTEGER NOT NULL CHECK (machine_id > 0),
    added_at INTEGER NOT NULL CHECK (added_at >= 0),
    added_by TEXT NOT NULL CHECK (added_by IN ('operator', 'program')),
    reason TEXT NOT NULL CHECK (reason <> ''),
    instance_id TEXT CHECK (instance_id <> ''),
    provider_message TEXT,
    CHECK ((added_by = 'program') = (instance_id IS NOT NULL)),
    CHECK ((added_by = 'program') = (provider_message IS NOT NULL)),
    PRIMARY KEY (provider, machine_id)
) STRICT"""
