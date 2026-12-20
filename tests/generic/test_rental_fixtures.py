#!/usr/bin/env python3
# Prove the running-rental builder records real accepted terms and keeps its locks.
"""Read every claim back through the state package's public read functions."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, VOLUME
from operation_support import busy
from rental_fixtures import running
from state_fixtures import bind, decided, viewed

from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.operations import resume
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.resources import Provenance
from compute_ops.core.state.snapshots import observe
from compute_ops.core.state.term_reads import accepted_terms, attached_volume
from compute_ops.providers.base.identity import ResourceId

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def test_running_holds_the_writer_and_the_operation(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        op_id = run.attempt.op_id
        assert busy(bound.root, op_id)
        with pytest.raises(WriterBusyError), writer(bound.root):
            pytest.fail("the writer must be held")
        (seen,) = observe(bound.root).operations
        assert (seen.work.outcome.op_id, seen.liveness) == (op_id, Liveness.ACTIVE)
        assert run.attempt.status is AttemptStatus.UNCONFIRMED
        assert run.attempt.quote == INSTANCE
    assert not busy(bound.root, op_id)


def test_fresh_volume_then_instance_keep_their_accepted_terms(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    with running(bound, FRESH) as run:
        assert run.attempt.quote == VOLUME
        disk = run.confirm("0011")
        machine = run.dispatch_instance()
        live = run.confirm("0009")
    assert machine.quote == INSTANCE
    assert (disk.slot, live.slot, live.attempt_id) == (None, 1, machine.attempt_id)
    with viewed(bound.root) as db:
        assert recorded_all(db) == (live, disk)
        assert accepted_terms(db, disk) == VOLUME
        assert accepted_terms(db, live) == INSTANCE
        mounted = attached_volume(db, machine.attempt_id)
        assert mounted == ResourceId(bound.account.provider, "0011")
        assert read_attempt(db, machine.attempt_id).status is AttemptStatus.CONFIRMED


def test_unclear_attempt_blocks_until_recovered_with_its_terms(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        run.unclear()
        sent = run.attempt
        with viewed(bound.root) as db:
            assert read_attempt(db, sent.attempt_id).status is AttemptStatus.UNCLEAR
            assert recorded_all(db) == ()
        found = run.confirm("0009", Provenance.RECOVERED)
    assert found.provenance is Provenance.RECOVERED
    with viewed(bound.root) as db:
        assert recorded_all(db) == (found,)
        assert accepted_terms(db, found) == INSTANCE
        assert read_attempt(db, sent.attempt_id).status is AttemptStatus.CONFIRMED


def test_finish_releases_only_the_lock_and_a_fresh_writer_resumes(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        op_id = run.attempt.op_id
        run.finish()
        assert not busy(bound.root, op_id)
    with writer(bound.root) as owner:
        resume(owner, decided(owner, bound.account, 9), op_id)
        assert busy(bound.root, op_id)
