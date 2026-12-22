#!/usr/bin/env python3
# Imported through compute_ops.maintenance: install a backup and assess it.
"""Join one session to the guarded installation; every decision stays there."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.api_maintenance import assessment_ports
from compute_ops.api_storage import qualified_storage
from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.restore_run import restore_state as install_and_assess
from compute_ops.providers.vast.destroy_send import PROVIDER
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.api_interaction import RestoreAnswers
    from compute_ops.api_storage import DurableStorage, RestoreSource
    from compute_ops.api_types import VastSession
    from compute_ops.core.recovery.restore_results import RestoreResult
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class _Accounts:
    """Read the incoming account through the session's own owner proof."""

    session: VastSession

    def verify(
        self, provider: str, expected: str
    ) -> VerifiedAccount | ProviderFailure | None:
        """Report what is proven now; the expected ID is never echoed back."""
        del expected
        if provider != PROVIDER:
            return None
        try:
            return self.session.verify(self.session.client)
        except VastApiError as error:
            return error.provider_failure


def restore_state(
    session: VastSession,
    source: RestoreSource,
    durable: DurableStorage,
    answers: RestoreAnswers,
    config_file: Path | None = None,
) -> RestoreResult:
    """Install the backup over the session's state area and assess it at once.

    Nothing is installed without the answers asked for, and nothing at the
    provider is changed. ``Restored`` means installed: read its ``recovery``,
    since the restoration may still be pending. ``PublicationUncertain`` must
    never be treated as not installed.
    """
    local = session.local
    storage = qualified_storage(durable)
    request = RestoreInput(
        root=local.root,
        source=source.backup,
        scratch=source.scratch,
        storage=storage,
    )
    install = InstallPorts(
        confirm=answers.confirm,
        accounts=_Accounts(session),
        pins=answers.pins,
        clock=local.clock,
    )
    assess = assessment_ports(session, answers.findings, config_file)
    return install_and_assess(request, install, assess)
