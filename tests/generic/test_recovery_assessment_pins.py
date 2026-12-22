#!/usr/bin/env python3
# Block recovery on a first pin interrupted during recovery itself.
"""The write intent and failed sync are real; the gate is asked before any prompt."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, codes, ports
from host_key_scene import line
from host_sync_support import HostSync
from installation_support import restore_copy
from record_host_key_fixtures import bare
from recovery_report_support import listing
from report_inventory_rows import inst

from compute_ops.core.recovery.assess_results import RecoveryPending, Stop
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_first import record_first
from compute_ops.core.state.pin_first_preview import FirstPlan, preview_first
from compute_ops.core.state.pin_first_write import Wanted
from compute_ops.core.state.recovery_snapshot import read_gate
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from host_key_scene import Scene

KEY = "SHA256:first"


def _interrupted_pin(this: Scene) -> None:
    access = this.access
    wanted = Wanted(this.held.identity, "proxy:100", KEY)
    preview = preview_first(this.root, this.account, wanted, access.reader)
    plan = FirstPlan(preview, KEY, line("first"))
    with (
        pytest.raises(StateError),
        writer(this.root, sync_directory=HostSync(this.root, 1)) as owner,
    ):
        record_first(owner, this.account, plan, access.reader, access.clock)


def test_an_interrupted_recovery_pin_blocks_without_a_question(tmp_path: Path) -> None:
    this = bare(tmp_path, adopt=True)
    observed = local_evidence(this.root).observed
    restore_copy(this.root, observed, this.account)
    _interrupted_pin(this)
    live = replace(inst("vast", "9"), label=this.held.instance.target.label)
    operator = Operator(this.root)
    script = listing(this.account, (live,), ())
    result = resume_recovery(this.root, ports(operator, script))
    assert isinstance(result, RecoveryPending)
    assert (result.stop, operator.prompts) == (Stop.BLOCKED, [])
    assert codes(result.blockers) == [Code.PENDING_PIN_CHANGE]
    assert result.blockers[0].ref == this.held.identity
    assert read_gate(this.root).pending is not None
