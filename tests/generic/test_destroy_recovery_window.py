#!/usr/bin/env python3
# Check consent is bound to the recovery state it was answered against.
"""A restore landing after the answer is refused under the writer, unsent."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import LIVE, deletes
from destroy_ledger import deletions
from destroy_records import instance
from destroy_recovery_support import asked, restore, restored_site
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from recovery_execution_support import actions

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_gone import known
from compute_ops.core.destroy_recovery import start
from compute_ops.core.destroy_tries import Tries
from compute_ops.core.preview_local import read_recorded
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.destroy_send import VastDeletionPort

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.destroy_run import Plan
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.transactions import Stamp


def previewed(place: Site) -> Stamp | None:
    """Read the recovery a preview of instance 9 would be bound to."""
    return read_recorded(place.access, ResourceKind.INSTANCE, "9").recovery


def opened(
    place: Site, plan: Plan, seen: Stamp | None, transport: ScriptedTransport
) -> Deletion:
    """Take the writer and open the deletion as the destroy flow would."""
    proof = require_proof(place.access.verify())
    target = Target(ResourceId(proof.provider, "9"), ResourceKind.INSTANCE)
    port = VastDeletionPort(scripted_client(transport))
    with writer(place.bound.root) as owner:
        check = known(target, port.observe(target))
        tries = Tries(port, place.access, owner, proof, target, plan.budget, plan.sleep)
        intent, _ = start(tries, check, seen, plan.confirmation)
        tries.release(intent.op_id)
        return intent


def refused_after_restore(place: Site, plan: Plan, match: str) -> None:
    """Answer, restore, then expect a refusal that sent and recorded nothing."""
    seen = previewed(place)
    assert seen is None
    restore(place)
    transport = ScriptedTransport([LIVE])
    with pytest.raises(StateError, match=match):
        opened(place, plan, seen, transport)
    assert deletes(transport.requests) == []
    assert deletions(place) == ()
    assert actions(place.bound.root) == []


def test_advance_consent_is_refused_when_a_restore_lands_after_the_check(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    refused_after_restore(place, place.plan(), "omit advance consent")


def test_an_answer_read_before_a_restore_is_refused_under_the_writer(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    refused_after_restore(place, asked(place), "run the command again")


def test_an_answer_read_against_the_pending_recovery_proceeds(tmp_path: Path) -> None:
    place, _ = restored_site(tmp_path)
    plan = asked(place)
    seen = previewed(place)
    assert seen is not None
    intent = opened(place, plan, seen, ScriptedTransport([LIVE]))
    assert deletions(place) == (("instance", "9", "pending"),)
    assert intent.identity.native_id == "9"
    assert actions(place.bound.root) == ["authorize"]
