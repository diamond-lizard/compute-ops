#!/usr/bin/env python3
# Check that a recovered resource keeps the terms of its original attempt.
"""A late positive match must not lose or replace the accepted offer."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY, identified, prepared
from deletion_support import LIVE, empty_ledger
from state_support import ACCOUNT, new_id, observed

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.resources import Provenance, recorded
from compute_ops.core.state.term_reads import accepted_terms, attached_volume
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_recovered_resource_keeps_its_accepted_terms(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    with ledger.write() as db:
        mark_unclear(db, ACCOUNT, sent.attempt_id, 2)
    created = identified(sent, LIVE.identity.native_id, 3)
    found = replace(created, provenance=Provenance.RECOVERED)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, found)
    with snapshot(ledger.path) as db:
        item = recorded(db, LIVE.identity, ResourceKind.INSTANCE)
        assert item is not None
        assert item.provenance is Provenance.RECOVERED
        assert accepted_terms(db, item) == INSTANCE
        assert attached_volume(db, sent.attempt_id) is None
