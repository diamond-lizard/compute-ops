#!/usr/bin/env python3
# Verify ordering after automatic volume cleanup is exhausted with make pytest.
"""A spent volume budget does not establish that its instance is gone."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, MOUNT, identified
from cleanup_support import cleanup, exhausted_disk, possible_instance, rechecked
from deletion_support import DISK, LIVE, Ledger
from startup_support import startup
from state_support import ACCOUNT, observed, owned

from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.completion import (
    MountEvidence,
    complete_rental,
    record_mount,
)
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.delete_resolution import observe_absence
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.resources import Provenance
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_late_instance_blocks_new_volume_consent_until_removed(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    spent = exhausted_disk(ledger, sent)
    assert spent.outcome is DeleteOutcome.EXHAUSTED
    result = identified(sent, LIVE.identity.native_id, 31)
    late = replace(result, provenance=Provenance.RECOVERED)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, late)
    before = observed(ledger.path)
    with pytest.raises(StateError, match="instance"):
        ledger.authorize(DISK)
    assert observed(ledger.path) == before
    instance = cleanup(ledger, sent.op_id, LIVE)
    ledger.reply(ledger.charge(instance, LIVE), Reply.DELETED)
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, sent.op_id, DISK)
    explicit = ledger.authorize(DISK, 1)
    assert explicit.op_id != spent.op_id
    assert ledger.read(spent) == spent
    assert ledger.charge(explicit, DISK).ordinal == 1


def test_late_instance_blocks_an_authorized_volume_try(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    spent = exhausted_disk(ledger, sent)
    with pytest.raises(StateError, match="label"):
        ledger.authorize(DISK)
    explicit = ledger.authorize(rechecked(ledger, sent), 2)
    with pytest.raises(StateError, match="label"):
        ledger.charge(explicit, DISK)
    result = identified(sent, LIVE.identity.native_id, 31)
    late = replace(result, provenance=Provenance.RECOVERED)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, late)
    before = observed(ledger.path)
    with pytest.raises(StateError, match="instance"):
        ledger.charge(explicit, rechecked(ledger, sent))
    assert observed(ledger.path) == before
    assert ledger.read(explicit) == explicit
    with snapshot(ledger.path) as db:
        assert cleanup_state(db, sent.op_id).first is LIVE.kind
    with ledger.write() as db:
        observe_absence(owned(db), ACCOUNT, replace(LIVE, presence=Presence.ABSENT), 32)
    assert ledger.charge(explicit, DISK).ordinal == 1
    assert ledger.read(spent) == spent


def test_successful_handoff_is_not_an_unfinished_cleanup(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    run.ssh()
    run.pin()
    evidence = MountEvidence(LIVE.identity, DISK.identity, MOUNT.path, MOUNT.level)
    with run.write() as db:
        record_mount(db, ACCOUNT, run.attempt_id, evidence, 8)
    with run.write() as db:
        complete_rental(db, ACCOUNT, run.attempt_id, 9)
    ledger = Ledger(run.path, run.owner)
    explicit = ledger.authorize(DISK)
    assert ledger.charge(explicit, DISK).ordinal == 1
