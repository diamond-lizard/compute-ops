#!/usr/bin/env python3
# Restore a real backup end to end and follow its gate to completion.
"""Installation consent covers a clean assessment; resume needs no backup."""

import shutil
from typing import TYPE_CHECKING

from assessment_run_support import Operator, ports, shown
from pin_support import fingerprints
from publication_support import storage
from report_inventory_rows import batch
from restore_install_script import Accounts, Script, clock
from restore_install_support import gate, ident, read_rows
from state_fixtures import bind

from compute_ops.core.recovery.assess_results import (
    RecoveryComplete,
    RecoveryPending,
)
from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.install_results import Declined
from compute_ops.core.recovery.restore_results import Restored, exit_status
from compute_ops.core.recovery.restore_run import restore_state
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.backup import backup_state
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path


def _request(tmp_path: Path) -> RestoreInput:
    (tmp_path / "origin").mkdir()
    origin = bind(tmp_path / "origin")
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    return RestoreInput(
        root=tmp_path / "state",
        source=backup_state(origin.root, fingerprints).path,
        scratch=scratch,
        storage=storage(tmp_path),
    )


def _installing(script: Script) -> InstallPorts:
    return InstallPorts(
        confirm=script, accounts=Accounts(), pins=fingerprints, clock=clock()
    )


def test_a_clean_restore_asks_only_for_installation(tmp_path: Path) -> None:
    asked = _request(tmp_path)
    script, operator = Script(asked.root), Operator(asked.root)
    result = restore_state(asked, _installing(script), ports(operator, shown()))
    assert isinstance(result, Restored)
    assert isinstance(result.recovery, RecoveryComplete)
    assert exit_status(result) == 0
    assert (script.asked, operator.prompts) == ([Decision.RESTORE], [])
    assert gate(asked.root) == []


def test_a_failed_assessment_resumes_without_the_backup(tmp_path: Path) -> None:
    asked = _request(tmp_path)
    provider = shown()
    provider.instances = ProviderCallError(
        ProviderFailure(FailureCause.NETWORK), "down"
    )
    used = ports(Operator(asked.root), provider)
    result = restore_state(asked, _installing(Script(asked.root)), used)
    assert isinstance(result, Restored)
    assert isinstance(result.recovery, RecoveryPending)
    assert exit_status(result) == 5
    assert gate(asked.root) != []
    installed = ident(asked.root)
    shutil.rmtree(asked.source)
    provider.instances = batch()
    resumed = resume_recovery(asked.root, used)
    assert isinstance(resumed, RecoveryComplete)
    assert resumed.installation_id == installed
    count = read_rows(asked.root, "SELECT count(*) FROM restoration")
    assert count == [(1,)]


def test_a_declined_restore_reads_no_provider(tmp_path: Path) -> None:
    asked = _request(tmp_path)
    script, provider = Script(asked.root), shown()
    script.answers[Decision.RESTORE] = False
    used = ports(Operator(asked.root), provider)
    result = restore_state(asked, _installing(script), used)
    assert isinstance(result, Declined)
    assert exit_status(result) == 1
    assert provider.calls == []
    assert not asked.root.exists()
