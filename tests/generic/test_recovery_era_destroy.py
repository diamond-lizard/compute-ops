#!/usr/bin/env python3
# Interrupt a destroy consented during recovery, resume the assessment, destroy again.
"""Resume blocks on the new consent and never retires it; its budget is kept."""

from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, disk, ports, shown
from destroy_answers import DELETED, EMPTY, LISTED, LIVE, deletes
from destroy_ledger import deletions, try_outcomes
from destroy_records import instance
from destroy_recovery_support import restore
from destroy_support import site
from fake_transport import ScriptedTransport
from recovery_execution_support import approve
from recovery_permissions_support import Answers, destroy_kind, gated, interrupted
from recovery_report_support import live
from resource_fixtures import adopted
from resource_fixtures import live as listed
from state_fixtures import viewed

from compute_ops.core.recovery.assess_results import RecoveryPending, Stop
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.state.resources import Resource

# the tries already charged when the destroy is repeated
CHARGED = {"approved": 0, "sent": 1, "last": 2}
TABLE = "SELECT outcome, retired_at FROM deletion"


def _consent(place: Site, recorded: Resource, stage: str) -> None:
    """Consent during recovery, then stop before or after a send was charged."""
    if stage == "approved":
        with writer(place.bound.root) as owner:
            approve(owner, listed(recorded))
    else:
        interrupted(place, recorded, last=stage == "last")


def _blockers(place: Site, recorded: Resource) -> list[tuple[Code, str | None]]:
    label = recorded.target.label
    if recorded.target.kind is ResourceKind.INSTANCE:
        script = shown(live(label))
    else:
        script = shown(disks=(disk(label),))
    root = place.bound.root
    found = resume_recovery(root, ports(Operator(root), script))
    assert isinstance(found, RecoveryPending)
    assert found.stop is Stop.BLOCKED
    return [
        (f.code, None if f.ref is None else f.ref.native_id) for f in found.blockers
    ]


@pytest.mark.parametrize("stage", list(CHARGED))
@pytest.mark.parametrize("kind", [ResourceKind.INSTANCE, ResourceKind.VOLUME])
def test_a_consent_given_during_recovery_survives_resume_and_keeps_its_budget(
    tmp_path: Path, kind: ResourceKind, stage: str
) -> None:
    place = site(tmp_path)
    native = "9" if kind is ResourceKind.INSTANCE else "11"
    if kind is ResourceKind.INSTANCE:
        recorded = instance(place)
        answers = [LIVE, DELETED, EMPTY]
    else:
        recorded = adopted(place.bound, native, kind)
        answers = [LISTED, DELETED]
    restore(place)
    _consent(place, recorded, stage)
    blockers = _blockers(place, recorded)
    assert (Code.PENDING_DELETION, native) in blockers
    assert Code.UNRETIRED_AUTHORITY not in [code for code, _ in blockers]
    with viewed(place.bound.root) as db:
        assert [tuple(row) for row in db.execute(TABLE)] == [("pending", None)]
    # a spent budget sends nothing: only the first look is answered
    transport = ScriptedTransport(answers[:1] if stage == "last" else answers)
    plan = Answers().plan(place)
    if stage == "last":
        with pytest.raises(StateError, match="budget is spent"):
            destroy_kind(place, kind, transport, plan)
        assert deletes(transport.requests) == []
        assert deletions(place) == ((kind.value, native, "exhausted"),)
        assert len(try_outcomes(place)) == CHARGED[stage]
    else:
        destroy_kind(place, kind, transport, plan)
        assert len(deletes(transport.requests)) == 1
        assert deletions(place) == ((kind.value, native, "deleted"),)
        assert len(try_outcomes(place)) == CHARGED[stage] + 1
    assert gated(place)
