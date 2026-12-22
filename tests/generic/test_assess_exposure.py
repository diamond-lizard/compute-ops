#!/usr/bin/env python3
# Disclose survivors, disappearances and stranded storage from retired work.
"""An acknowledgement never says an earlier delete was cancelled."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from assessment_run_support import retiring
from assessment_support import (
    DISK,
    LABEL,
    MACHINE,
    RUNNING,
    STORAGE,
    deletion,
    installed,
    operation,
    record,
)

from compute_ops.core.recovery.assess_classify import Verdict, classify
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from compute_ops.core.recovery.assess_classify import Classification
    from compute_ops.providers.base.provider_inventory import InstanceInfo

RATE = PublishedRate(amount=Decimal("0.7"), currency="USD", unit="hour")
LIVE = replace(RUNNING, label=LABEL, compute_rate=RATE)
DISK_LIVE = replace(STORAGE, label=LABEL, size_gb=50)


@pytest.mark.parametrize("in_flight", [False, True])
def test_a_retired_delete_of_a_live_target_keeps_its_risk(*, in_flight: bool) -> None:
    asked = operation(deletion(in_flight=in_flight))
    result = classify(installed(asked, records=(record(),), live=(LIVE,)))
    assert result.verdict is Verdict.ACKNOWLEDGE
    (found,) = result.acknowledgements
    assert (found.code, found.detail) == (Code.SURVIVING_TARGET, "retired")
    assert (found.may_take_effect, found.rate, found.ref) == (in_flight, RATE, MACHINE)


def test_an_exhausted_delete_of_an_unrecorded_target_is_disclosed() -> None:
    asked = operation(deletion(outcome=DeleteOutcome.EXHAUSTED))
    (found,) = classify(installed(asked, live=(RUNNING,))).acknowledgements
    assert (found.code, found.detail) == (Code.SURVIVING_TARGET, "exhausted")


def test_an_absent_target_is_a_disappearance_not_a_cancellation() -> None:
    asked = operation(deletion(in_flight=True))
    (found,) = classify(installed(asked, records=(record(),))).acknowledgements
    assert (found.code, found.detail) == (Code.DISAPPEARED, "after_destroy")
    assert found.may_take_effect is False


def test_unverifiable_presence_blocks() -> None:
    asked = operation(deletion())
    result = classify(installed(asked, coverage=Coverage.PARTIAL))
    assert result.verdict is Verdict.BLOCKED
    assert Code.UNVERIFIED_TARGET in {f.code for f in result.blockers}
    assert result.acknowledgements == ()


def test_a_blocker_takes_precedence_over_a_survivor() -> None:
    renamed = replace(LIVE, label="renamed")
    asked = operation(deletion())
    result = classify(installed(asked, records=(record(),), live=(renamed,)))
    assert result.verdict is Verdict.BLOCKED
    assert [f.code for f in result.acknowledgements] == [Code.SURVIVING_TARGET]


def test_a_retired_fresh_volume_needs_retention_acknowledgement() -> None:
    snapshot = installed(records=(record(DISK),), live=(DISK_LIVE,))
    assert classify(snapshot).verdict is Verdict.CLEAN
    (found,) = classify(retiring(snapshot, DISK)).acknowledgements
    assert (found.code, found.ref, found.size_gb) == (Code.STRANDED_VOLUME, DISK, 50)


def test_changed_exposure_invalidates_an_earlier_classification() -> None:
    def seen(row: InstanceInfo) -> Classification:
        asked = operation(deletion())
        return classify(installed(asked, records=(record(),), live=(row,)))

    dearer = replace(LIVE, compute_rate=replace(RATE, amount=Decimal("0.9")))
    assert seen(LIVE) == seen(LIVE)
    assert seen(LIVE) != seen(dearer)
