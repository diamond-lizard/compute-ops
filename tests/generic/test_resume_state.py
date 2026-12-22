#!/usr/bin/env python3
# Check an interrupted or broken resume leaves a gate that resumes later.
"""Interruptions are settled from the gate; programming errors propagate."""

from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, disk, ports, shown, stranded
from recovery_permissions_support import gated

from compute_ops.core.recovery.assess_results import (
    RecoveryComplete,
    RecoveryPending,
    Stop,
)
from compute_ops.core.recovery.resume_run import resume_recovery

if TYPE_CHECKING:
    from pathlib import Path


def _interrupt() -> None:
    raise KeyboardInterrupt


def _end_input() -> None:
    raise EOFError


@pytest.mark.parametrize(
    ("where", "stop"),
    [
        ("listing", Stop.INTERRUPTED),
        ("question", Stop.INTERRUPTED),
        ("end_of_input", Stop.DECLINED),
    ],
)
def test_an_interruption_keeps_the_gate_and_resumes(
    tmp_path: Path, where: str, stop: Stop
) -> None:
    place, stored = stranded(tmp_path)
    operator = Operator(place.bound.root)
    script = shown(disks=(disk(stored.target.label),))
    if where == "listing":
        script.during = _interrupt
    else:
        operator.during = _interrupt if where == "question" else _end_input
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryPending)
    assert result.stop is stop
    assert gated(place)
    script.during = operator.during = None
    again = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(again, RecoveryComplete)


def _broken() -> None:
    raise TypeError


def test_a_programming_error_is_not_read_as_missing_access(tmp_path: Path) -> None:
    place, _ = stranded(tmp_path)
    script = shown()
    script.during = _broken
    with pytest.raises(TypeError):
        resume_recovery(place.bound.root, ports(Operator(place.bound.root), script))
    assert gated(place)
