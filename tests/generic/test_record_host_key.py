#!/usr/bin/env python3
# Check a verified key is recorded for an unpinned instance, and nothing else.
"""Both rented and adopted instances; trust is new, independent and local only."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_state import trusts
from pin_support import slot_file
from record_host_key_fixtures import bare
from record_host_key_support import readiness_of, record
from state_fixtures import viewed

from compute_ops.core.host_key_record_types import Recorded
from compute_ops.core.state.pin_evidence import PinSource
from compute_ops.core.state.pins import host_key, pending_pin

if TYPE_CHECKING:
    from pathlib import Path

PARTS = ["instance vast:9", "(label compute_ops_", "at proxy:100", "SHA256:first"]


@pytest.mark.parametrize("adopt", [False, True])
def test_a_verified_key_is_recorded_on_an_empty_slot(
    tmp_path: Path, *, adopt: bool
) -> None:
    this = bare(tmp_path, adopt=adopt)
    before, operator = readiness_of(this), Operator()
    done = record(this, operator)
    assert (done.kind, done.endpoint, done.expected) == (
        Recorded.FIRST,
        "proxy:100",
        "SHA256:first",
    )
    assert (done.replaced, done.restored, done.recovery_pending) == (None, False, False)
    assert slot_file(this.root).read_bytes() == b"[proxy]:100 ssh-ed25519 first\n"
    assert trusts(this, "SHA256:first")
    assert readiness_of(this) == before
    with viewed(this.root) as db:
        saved = host_key(db, this.target.slot)
        assert saved is not None
        assert saved.source is PinSource.INDEPENDENT
        assert pending_pin(db, this.target.slot) is None
    text = operator.shown.getvalue()
    assert all(part in text for part in PARTS)
    assert f"recorded by: {'manual' if adopt else 'rental'}" in text


def test_only_reads_reach_the_provider_and_no_key_path_is_involved(
    tmp_path: Path,
) -> None:
    this = bare(tmp_path)
    record(this)
    assert {request.method for request in this.transport.requests} == {"GET"}
    assert this.observer.calls == [("proxy", 100)] * 2
    assert len(this.verifier.clients) == 2
