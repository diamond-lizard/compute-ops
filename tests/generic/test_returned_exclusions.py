#!/usr/bin/env python3
# Check which listed instances are not returned ones.
"""A current record, a stranger or an acknowledged delete is never returned."""

from typing import TYPE_CHECKING

from destroy_records import instance
from destroy_support import site
from resource_fixtures import live
from returned_adoption_support import deleted, manual_record
from returned_scene_support import found, gone_record
from state_fixtures import decided, viewed

from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operations import begin
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_current_foreign_and_unlabelled_instances_are_not_returned(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    label = instance(place).target.label
    stranger = "compute_ops_" + "ab" * 16
    rows = [("9", label), ("55", label), ("70", stranger), ("71", "x"), ("72", None)]
    assert found(place, *rows) == ()


def test_a_new_manual_record_for_a_past_id_is_not_returned(tmp_path: Path) -> None:
    place = site(tmp_path)
    deleted(place)
    record = manual_record(place)
    assert found(place, ("9", record.target.label)) == ()


def test_an_acknowledged_unconfirmed_delete_is_left_to_the_charges(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    label = gone_record(place)
    assert len(found(place, ("9", label))) == 1
    with viewed(place.bound.root) as db:
        record = recorded(db, ResourceId("vast", "9"), ResourceKind.INSTANCE)
    assert record is not None
    consent = Consent(live(record), DeleteBudget(1, 30), confirmed=True)
    account = place.bound.account
    with writer(place.bound.root) as owner:
        intent = begin(owner, decided(owner, account, 30), consent)
        assert isinstance(intent, Deletion)
        spent = debit(owner, decided(owner, account, 31), intent, live(record))
        reply = Receipt(spent, DeleteReport(Reply.DELETED))
        settle(owner, decided(owner, account, 32), reply)
    assert found(place, ("9", label)) == ()
