#!/usr/bin/env python3
# Check reports name an acknowledged delete and never claim its tries are spent.
"""Real state throughout; listings are scripted, with make pytest."""

from dataclasses import replace
from typing import TYPE_CHECKING

import rental_charge_support as rc
from acknowledged_support import ABSENT, ACK, LIVE, Listings
from deletion_support import LIVE as LIVE_TARGET
from destroy_ledger import recorded
from destroy_support import site_from_bound
from handoff_support import exhausted
from operation_support import decision, destroy
from rent_delivery_support import Site, plan_of, ports_of
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import issues_for, seen_instance
from sighting_support import unseen
from state_support import ACCOUNT
from test_rent_delivery import go
from test_unseen_cleanup import never_ready
from unseen_deleted_support import Blind

from compute_ops.core.rent_unseen import look_for_unseen
from compute_ops.core.rental_charge_choice import describe
from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.reports.report_issue_command import issue_command
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.snapshots import observe
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from pathlib import Path


def test_listed_and_absent_are_named_as_acknowledged(tmp_path: Path) -> None:
    spent = exhausted(tmp_path, Reply.DELETED, limit=3)
    row = seen_instance(spent.identity.native_id)
    (listed,) = issues_for(tmp_path, Script("vast", ACCOUNT, batch(row)))
    assert (listed.type, listed.stage) == (
        IssueType.DESTROY_FAILED,
        "delete_acknowledged",
    )
    assert listed.remaining is None
    assert "still listed" in (listed.action or "")
    assert "exhausted" not in (listed.action or "")
    (absent,) = issues_for(tmp_path, Script("vast", ACCOUNT, batch()))
    assert (absent.type, absent.stage) == (
        IssueType.GONE_AFTER_DESTROY,
        "delete_acknowledged",
    )
    command = issue_command(absent, DEFAULT_TOOL_IDENTITY)
    assert command is not None
    assert command[1] == "destroy-instance"
    actions = [item.action or "" for item in operation_issues(observe(tmp_path))]
    assert any("acknowledged deleting" in action for action in actions)


def test_an_older_acknowledgement_still_counts_when_absent(tmp_path: Path) -> None:
    exhausted(tmp_path, Reply.DELETED)
    with writer(tmp_path) as owner:
        intent = destroy(owner)
        charged = debit(owner, decision(owner, 11), intent, LIVE_TARGET)
        refused = Receipt(charged, DeleteReport(Reply.REFUSED))
        settle(owner, decision(owner, 12), refused)
    (absent,) = issues_for(tmp_path, Script("vast", ACCOUNT, batch()))
    assert absent.stage == "delete_acknowledged"


def test_an_unconfirmed_unseen_acknowledgement_waits(tmp_path: Path) -> None:
    port = Blind([Presence.ABSENT], [ACK])
    place = Site(parent=tmp_path, port=port)
    ports = replace(ports_of(place), target=never_ready(sighted=False))
    go(place, plan_of(place), ports)
    gone, later = Listings([LIVE], listings=[ABSENT]), site_from_bound(place.bound)
    hidden = rc.assessed(later, rc.resolving(later, gone))
    assert Presence.UNKNOWN in [item.presence for item in hidden.items]
    actions = [i.action or "" for i in operation_issues(observe(later.access.root))]
    assert any("stays pending until it is seen" in action for action in actions)
    assert unseen(place.access.root) == ["4242"]
    shown = Listings([LIVE])
    with writer(place.access.root) as owner:
        look_for_unseen(owner, place.access, rc.resolving(later, shown))
    assert unseen(place.access.root) == []
    listed = rc.assessed(later, rc.resolving(later, shown))
    assert "deletion acknowledged" in describe(listed, "compute-ops")
    rc.assessed(later, rc.resolving(later, gone))
    assert ("instance", "4242") not in recorded(later)
    assert port.sends == [("instance", "4242")]
    assert shown.sends == gone.sends == []
