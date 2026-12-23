#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_library_api_ownership.py
"""The public opener proves the account; a foreign one completes no recovery."""

from itertools import count
from typing import TYPE_CHECKING

from destroy_ledger import recorded
from destroy_records import instance
from destroy_recovery_support import restore
from destroy_support import site_from_bound
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from library_api_support import Declines
from ownership_wire import BOUND, Owned
from state_fixtures import ScriptedOwner, bind, viewed

from compute_ops.api import LocalState, RetryConfig, VastSession, open_vast_session
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.maintenance import resume_recovery
from compute_ops.providers.vast.account_access import personal_account_verifier

if TYPE_CHECKING:
    from pathlib import Path

RETRY = RetryConfig(1, 1, 1)


def test_the_opened_session_proves_through_the_client_it_is_given(
    tmp_path: Path,
) -> None:
    local = LocalState(tmp_path / "state", count(5).__next__)
    wire = Owned(ScriptedTransport([]))
    with open_vast_session("not-a-real-key", local, RETRY) as session:
        proof = session.verify(scripted_client(wire))
    assert proof is not None
    assert (proof.account_id, proof.verified_at) == ("42", 5)
    assert len(wire.requests) == 2


def test_a_foreign_account_assesses_no_restored_resource_as_gone(
    tmp_path: Path,
) -> None:
    parent = tmp_path / "site"
    parent.mkdir()
    place = site_from_bound(bind(parent, ScriptedOwner((BOUND,))))
    instance(place)
    restore(place)
    wire = Owned(ScriptedTransport([]), account=99)
    local = LocalState(place.access.root, place.access.clock)
    client = scripted_client(wire)
    verify = personal_account_verifier(local.clock)
    result = resume_recovery(VastSession(client, verify, local), Declines())
    assert result.exit_status != 0
    assert wire.others == []
    assert recorded(place) == (("instance", "9"),)
    with viewed(place.access.root) as db:
        assert pending_recovery(db) is not None
