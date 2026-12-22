#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_run to compose the core restoration calls.
"""Supply ports only; installation and assessment policy stay in the library."""

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from compute_ops.api_restore import _Accounts
from compute_ops.api_storage import DurableStorage, qualified_storage
from compute_ops.core.recovery.assess_ports import AssessPorts
from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.restore_run import restore_state
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.reports.inventory_results import Unavailable
from compute_ops.providers.base.provider_failures import ProviderFailure
from compute_ops.providers.vast.report_inventory import PROVIDER, report_inventory

if TYPE_CHECKING:
    from compute_ops.api_interaction import RestoreAnswers
    from compute_ops.cli.restore_access import Access
    from compute_ops.core.recovery.assess_results import ResumeResult
    from compute_ops.core.recovery.restore_results import RestoreResult
    from compute_ops.core.reports.inventory_results import Scope
    from compute_ops.maintenance import FindingsPrompter
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class _IncomingAccounts:
    """Answer from the session when there is one, else with why there is none."""

    access: Access

    def verify(
        self, provider: str, expected: str
    ) -> VerifiedAccount | ProviderFailure | None:
        """Report what is proven now for the incoming account."""
        session = self.access.session
        if not isinstance(session, ProviderFailure):
            return _Accounts(session).verify(provider, expected)
        return session if provider == PROVIDER else None


def _assessment(
    access: Access, confirm: FindingsPrompter, config_file: Path | None
) -> AssessPorts:
    session = access.session
    source: Scope = (
        Unavailable(PROVIDER, session)
        if isinstance(session, ProviderFailure)
        else report_inventory(session.client, session.verify)
    )
    return AssessPorts(
        scopes=(source, *access.others),
        confirm=confirm,
        clock=access.local.clock,
        tool=access.local.tool,
        config_file=config_file,
    )


def install(
    access: Access,
    backup: Path,
    ancestor: Path,
    answers: RestoreAnswers,
    config_file: Path | None,
) -> RestoreResult:
    """Install ``backup`` under the declared ancestor and assess it at once."""
    storage = qualified_storage(DurableStorage(ancestor))
    ports_in = _IncomingAccounts(access)
    with TemporaryDirectory(prefix="compute-ops-restore-") as scratch:
        request = RestoreInput(
            root=access.local.root,
            source=backup,
            scratch=Path(scratch),
            storage=storage,
        )
        ports = InstallPorts(
            confirm=answers.confirm,
            accounts=ports_in,
            pins=answers.pins,
            clock=access.local.clock,
        )
        assess = _assessment(access, answers.findings, config_file)
        return restore_state(request, ports, assess)


def resume(
    access: Access, confirm: FindingsPrompter, config_file: Path | None
) -> ResumeResult:
    """Assess the pending restoration again; nothing is installed."""
    ports = _assessment(access, confirm, config_file)
    return resume_recovery(access.local.root, ports)
