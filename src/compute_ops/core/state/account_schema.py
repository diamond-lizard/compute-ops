#!/usr/bin/env python3
# Declare the account binding and installation tables of the state catalog.
"""Account identity and installation revision are fixed once written."""

from typing import Final

BINDING_SCHEMA: Final = """CREATE TABLE binding (
    provider TEXT NOT NULL PRIMARY KEY
        CHECK (provider <> '' AND instr(provider, ':') = 0),
    account_id TEXT NOT NULL CHECK (account_id <> ''),
    verified_at INTEGER NOT NULL CHECK (verified_at >= 0),
    UNIQUE (provider, account_id)
) STRICT"""

INSTALLATION_SCHEMA: Final = """CREATE TABLE installation (
    singleton INTEGER NOT NULL PRIMARY KEY CHECK (singleton = 1),
    installation_id TEXT NOT NULL UNIQUE CHECK (
        length(CAST(installation_id AS BLOB)) = 32
        AND length(installation_id) = 32 AND installation_id NOT GLOB '*[^0-9a-f]*'
        AND substr(installation_id, 13, 1) = '4'
        AND substr(installation_id, 17, 1) IN ('8', '9', 'a', 'b')
    ),
    revision INTEGER NOT NULL CHECK (revision > 0),
    primary_provider TEXT NOT NULL REFERENCES binding(provider)
) STRICT"""
