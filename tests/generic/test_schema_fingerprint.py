#!/usr/bin/env python3
# Tie the saved-state version to the declared catalog with make pytest.
"""A changed catalog must not ship under an unchanged schema version."""

from hashlib import sha256

from compute_ops.core.state.schema import _EXPECTED, SCHEMA_VERSION

# A mismatch means existing state may be refused. If the tables changed, raise
# SCHEMA_VERSION first, then update both values. Before updating them, ask:
# - Do new tables, columns or rules need tests?
# - Do old-state tests still represent old state?
# - Should older state now be upgraded instead of refused?
LAYOUT = (6, "d12236f5916b72a6e10d1a6dd70c06ca348aa77cb6f1417cff52702d86c293f1")


def test_the_catalog_matches_its_schema_version() -> None:
    catalog = "\0".join(sorted(_EXPECTED)).encode()
    assert (SCHEMA_VERSION, sha256(catalog).hexdigest()) == LAYOUT
