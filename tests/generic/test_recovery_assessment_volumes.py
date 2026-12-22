#!/usr/bin/env python3
# Check left-over fresh volumes: gone, unknown, after settlement and retained.
"""No creation is replayed or deletion started; presence decides the answer."""

from typing import TYPE_CHECKING

from assessment_run_support import Operator, codes, disk, ports, shown, stranded
from recovery_permissions_support import gated
from recovery_report_support import fresh_unclear_instance, retained_volume
from report_inventory_rows import batch
from state_support import ACCOUNT

from compute_ops.core.recovery.assess_results import (
    RecoveryComplete,
    RecoveryPending,
)
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.recovery_progress import Action, Resolution, repair
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt


def _release(root: Path, sent: Attempt) -> None:
    kind = ResourceKind.INSTANCE
    reason = ReleaseReason.SETTLEMENT
    answer = Settlement(
        sent.attempt_id, kind, sent.label, negative=True, decision=reason
    )
    action = Resolution(
        action=Action.RELEASE, kind=kind, attempt_id=sent.attempt_id, at=105
    )
    with writer(root) as owner:
        expected = local_evidence(root).observed
        with (
            installation(root, owner) as tree,
            connection(tree.path, tree) as db,
            repair(db, expected, ACCOUNT, action),
        ):
            release_attempt(db, ACCOUNT, answer, 105)


def test_an_absent_volume_names_its_forget_command(tmp_path: Path) -> None:
    place, _ = stranded(tmp_path)
    operator = Operator(place.bound.root)
    result = resume_recovery(place.bound.root, ports(operator, shown()))
    (prompt,) = operator.prompts
    assert codes(prompt.findings) == [Code.DISAPPEARED]
    command = ("compute-ops", "forget", "--volume", "vast:11")
    assert prompt.forget_commands == (command,)
    assert isinstance(result, RecoveryComplete)


def test_an_unknown_volume_blocks(tmp_path: Path) -> None:
    place, _ = stranded(tmp_path)
    operator = Operator(place.bound.root)
    script = shown()
    script.volumes = batch(complete=False)
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryPending)
    assert Code.UNVERIFIED_TARGET in codes(result.blockers)
    assert operator.prompts == []


def test_a_negative_settlement_leaves_only_the_volume(tmp_path: Path) -> None:
    place, stored, sent = fresh_unclear_instance(tmp_path)
    operator = Operator(place.bound.root)
    script = shown(disks=(disk(stored.target.label),))
    blocked = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(blocked, RecoveryPending)
    assert codes(blocked.blockers) == [Code.UNRESOLVED_CREATION]
    _release(place.bound.root, sent)
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryComplete)
    assert codes(result.acknowledged) == [Code.STRANDED_VOLUME]


def test_a_retained_volume_is_still_acknowledged(tmp_path: Path) -> None:
    place, attempt = retained_volume(tmp_path)
    operator = Operator(place.bound.root, answer=False)
    script = shown(disks=(disk(attempt.label),))
    resume_recovery(place.bound.root, ports(operator, script))
    (prompt,) = operator.prompts
    assert codes(prompt.findings) == [Code.STRANDED_VOLUME]
    assert gated(place)
