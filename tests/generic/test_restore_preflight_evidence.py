#!/usr/bin/env python3
# Capture unresolved creations, links and deletes from real disposable state.
"""Each fact is read from durable rows, never inferred or defaulted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import POLICY, VOLUME
from deletion_support import DISK, empty_ledger
from rental_fixtures import running
from restore_preflight_support import fresh_unclear
from state_fixtures import bind
from state_support import ACCOUNT

from compute_ops.core.recovery.preflight_evidence import capture_exposure
from compute_ops.core.recovery.preflight_outgoing import capture_outgoing
from compute_ops.core.recovery.preflight_types import DeleteExposure, VolumeAttachment
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.rental import Attachment, MountLevel
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


def test_plain_unresolved_instance_has_no_volume_link(tmp_path: Path) -> None:
    with running(bind(tmp_path), POLICY) as execution:
        seen = capture_outgoing(execution.owner).exposure
    (create,) = seen.creates
    assert (create.account, create.volume) == (ACCOUNT.account_id, None)
    assert create.attempt.attempt_id == execution.attempt.attempt_id
    assert (seen.gaps, seen.unreadable_creates) == ((), ())
    assert seen.bindings == ((ACCOUNT.provider, ACCOUNT.account_id),)
    assert seen.stamp is not None


def test_existing_volume_link_keeps_the_known_native_id(tmp_path: Path) -> None:
    old = ResourceId(ACCOUNT.provider, "vol-old")
    attach = Attachment("/data", MountLevel.EXACT, 120, old)
    with running(bind(tmp_path), replace(POLICY, attachment=attach)) as execution:
        (create,) = capture_outgoing(execution.owner).exposure.creates
    link = create.volume
    assert link is not None
    assert (link.mode, link.volume, link.fresh) == (
        VolumeAttachment.EXISTING,
        old,
        None,
    )


def test_fresh_volume_link_carries_the_exact_volume_attempt(tmp_path: Path) -> None:
    with fresh_unclear(tmp_path) as (execution, volume):
        seen = capture_outgoing(execution.owner).exposure
    (create,) = seen.creates
    link = create.volume
    assert create.attempt.status is AttemptStatus.UNCLEAR
    assert link is not None
    assert link.mode is VolumeAttachment.FRESH
    assert link.volume == ResourceId(ACCOUNT.provider, "vol-fresh")
    assert link.fresh is not None
    assert link.fresh.attempt_id == volume.attempt_id
    assert (link.fresh.status, link.fresh.result_id) == (
        AttemptStatus.CONFIRMED,
        "vol-fresh",
    )
    assert [c.quote for c in seen.charges] == [VOLUME]
    assert seen.gaps == ()


@pytest.mark.parametrize("reply", [None, Reply.UNKNOWN])
def test_dispatched_volume_delete_is_exposed_until_resolved(
    tmp_path: Path, reply: Reply | None
) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK)
    debit = ledger.charge(intent, DISK)
    if reply is not None:
        ledger.reply(debit, reply)
    with snapshot(ledger.path) as db:
        seen = capture_exposure(db, ledger.path)
    assert seen.volume_deletes == (
        DeleteExposure(
            account=ACCOUNT.account_id,
            identity=DISK.identity,
            delete_id=intent.delete_id,
            ordinal=1,
        ),
    )
    assert seen.gaps == ()


def test_authorized_but_undispatched_delete_is_not_exposed(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    ledger.authorize(DISK)
    with snapshot(ledger.path) as db:
        assert capture_exposure(db, ledger.path).volume_deletes == ()
