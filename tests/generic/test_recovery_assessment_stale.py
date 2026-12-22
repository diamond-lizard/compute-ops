#!/usr/bin/env python3
# Check that consent never outlives the assessment it was given for.
"""Facts change while the question is open; the writer covers each inventory."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, disk, ports, shown, stranded
from destroy_recovery_support import restore
from recovery_permissions_support import gated
from report_inventory_rows import batch
from restore_install_changes import adopt_in_recovery
from state_support import ACCOUNT

from compute_ops.core.recovery.assess_results import (
    RecoveryComplete,
    RecoveryPending,
    RecoverySuperseded,
    Stop,
)
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from pathlib import Path

RATE = PublishedRate(amount=Decimal("0.2"), currency="USD", unit="GB-month")


@pytest.mark.parametrize("change", ["rate", "absent", "account", "revision"])
def test_a_change_during_the_question_voids_the_answer(
    tmp_path: Path, change: str
) -> None:
    place, stored = stranded(tmp_path)
    row = disk(stored.target.label)
    script = shown(disks=(row,))

    def alter() -> None:
        if change == "rate":
            script.volumes = batch(replace(row, storage_rate=RATE))
        elif change == "absent":
            script.volumes = batch()
        elif change == "account":
            script.proof = replace(ACCOUNT, account_id="other")
        else:
            adopt_in_recovery(tmp_path)

    operator = Operator(place.bound.root, during=alter)
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryPending)
    assert result.stop is Stop.CHANGED
    assert gated(place)


def test_a_replacing_restore_is_never_completed_by_old_consent(tmp_path: Path) -> None:
    place, stored = stranded(tmp_path)
    operator = Operator(place.bound.root, during=lambda: restore(place))
    script = shown(disks=(disk(stored.target.label),))
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoverySuperseded)
    assert result.exit_status == 5
    assert gated(place)


def test_a_completion_by_another_caller_is_reported_as_durable(tmp_path: Path) -> None:
    place, stored = stranded(tmp_path)
    root, row = place.bound.root, disk(stored.target.label)

    def finish() -> None:
        other = ports(Operator(root), shown(disks=(row,)))
        assert isinstance(resume_recovery(root, other), RecoveryComplete)

    operator = Operator(root, during=finish)
    result = resume_recovery(root, ports(operator, shown(disks=(row,))))
    assert isinstance(result, RecoveryComplete)
    assert (result.acknowledged, result.by_this_call) == ((), False)


def _writer_busy(root: Path) -> bool:
    try:
        with writer(root):
            return False
    except WriterBusyError:
        return True


def test_the_writer_is_held_across_both_inventories(tmp_path: Path) -> None:
    place, stored = stranded(tmp_path)
    root = place.bound.root
    held: list[bool] = []
    script = shown(disks=(disk(stored.target.label),))
    script.during = lambda: held.append(_writer_busy(root))
    result = resume_recovery(root, ports(Operator(root), script))
    assert isinstance(result, RecoveryComplete)
    assert held == [True, True]
