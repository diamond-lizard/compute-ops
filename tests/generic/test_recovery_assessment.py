#!/usr/bin/env python3
# Check resume completion, the single explicit question and refusal to resume.
"""A clean assessment needs no question; findings need exactly one fresh yes."""

from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, codes, disk, ports, shown, stranded
from destroy_recovery_support import restore
from destroy_support import site
from recovery_permissions_support import gated
from report_inventory_rows import inst

from compute_ops.core.recovery.assess_results import (
    NoRecovery,
    RecoveryComplete,
    RecoveryPending,
    Stop,
)
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.provider_inventory import InstanceInfo


@pytest.mark.parametrize("rows", [(), (inst("vast", "55"),)])
def test_a_clean_or_foreign_only_resume_asks_nothing(
    tmp_path: Path, rows: tuple[InstanceInfo, ...]
) -> None:
    place = site(tmp_path)
    restore(place)
    operator = Operator(place.bound.root)
    result = resume_recovery(place.bound.root, ports(operator, shown(*rows)))
    assert isinstance(result, RecoveryComplete)
    assert (result.acknowledged, operator.prompts) == ((), [])
    assert not gated(place)


def test_an_acknowledged_volume_completes_once(tmp_path: Path) -> None:
    place, stored = stranded(tmp_path)
    operator = Operator(place.bound.root)
    script = shown(disks=(disk(stored.target.label),))
    result = resume_recovery(place.bound.root, ports(operator, script))
    (prompt,) = operator.prompts
    assert codes(prompt.findings) == [Code.STRANDED_VOLUME]
    assert prompt.findings[0].size_gb == 8
    assert isinstance(result, RecoveryComplete)
    assert result.acknowledged == prompt.findings
    assert result.by_this_call
    calls = list(script.calls)
    again = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(again, NoRecovery)
    assert (again.exit_status, script.calls) == (1, calls)


@pytest.mark.parametrize("answer", [False, None])
def test_only_an_explicit_yes_lifts_the_gate(
    tmp_path: Path, *, answer: bool | None
) -> None:
    place, stored = stranded(tmp_path)
    operator = Operator(place.bound.root, answer)
    script = shown(disks=(disk(stored.target.label),))
    chosen = tmp_path / "chosen.yaml"
    result = resume_recovery(place.bound.root, ports(operator, script, config=chosen))
    assert isinstance(result, RecoveryPending)
    assert (result.stop, result.exit_status) == (Stop.DECLINED, 5)
    command = ("compute-ops", "restore-state", "--resume")
    assert result.next_step == (*command, "--config-file", str(chosen))
    assert gated(place)


@pytest.mark.parametrize("missing", [False, True])
def test_resume_needs_an_incomplete_restoration(
    tmp_path: Path, *, missing: bool
) -> None:
    root = tmp_path / "absent" if missing else site(tmp_path).bound.root
    script = shown()
    result = resume_recovery(root, ports(Operator(root), script))
    assert isinstance(result, NoRecovery)
    assert (result.determined, script.calls) == (True, [])
