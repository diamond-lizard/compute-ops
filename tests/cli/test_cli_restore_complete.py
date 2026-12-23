#!/usr/bin/env python3
# Check how a completed restoration is reported with make pytest.
"""Completion comes from the core boundary over a completely listed provider."""

from typing import TYPE_CHECKING

from assessment_run_support import Operator, ports, shown
from cli_restore_support import plain_backup
from pin_support import fingerprints
from publication_support import storage
from restore_install_script import Accounts, Script, clock

from compute_ops.api_outcomes import restore_exit
from compute_ops.cli.restore_recovery_text import recovery_lines
from compute_ops.cli.restore_result_text import result_lines
from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.restore_run import restore_state
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path

    from report_inventory_support import Script as Provider

    from compute_ops.core.recovery.restore_results import RestoreResult


def _restored(tmp_path: Path, provider: Provider) -> RestoreResult:
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    root = tmp_path / "state"
    asked = RestoreInput(
        root=root,
        source=plain_backup(tmp_path),
        scratch=scratch,
        storage=storage(tmp_path),
    )
    install = InstallPorts(
        confirm=Script(root), accounts=Accounts(), pins=fingerprints, clock=clock()
    )
    return restore_state(asked, install, ports(Operator(root), provider))


def test_a_completed_installation_reports_success(tmp_path: Path) -> None:
    result = _restored(tmp_path, shown())
    lines = result_lines(result)
    assert restore_exit(result) == 0, lines
    assert lines[0].startswith("Backup installed")
    # The fixture's synthetic pin is unrecorded and holds no key.
    slot = "slot 0000000000000001"
    assert lines[1:] == [
        f"Warning: host-key pin in {slot} was not restored: discrepant",
        f"Warning: the backup recorded a pin discrepancy in {slot}: malformed_file",
        f"Warning: the backup recorded a pin discrepancy in {slot}: unrecorded_file",
        "Recovery is complete.",
    ]


def test_a_completed_resume_reports_success(tmp_path: Path) -> None:
    provider = shown()
    provider.instances = ProviderCallError(
        ProviderFailure(FailureCause.NETWORK), "down"
    )
    assert restore_exit(_restored(tmp_path, provider)) == 5
    provider.instances = shown().instances
    used = ports(Operator(tmp_path / "state"), provider)
    resumed = resume_recovery(tmp_path / "state", used)
    assert resumed.exit_status == 0, recovery_lines(resumed)
    assert recovery_lines(resumed) == ["Recovery is complete."]
