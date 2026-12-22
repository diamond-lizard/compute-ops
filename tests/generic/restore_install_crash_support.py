#!/usr/bin/env python3
# Run the real restore coordinator in a disposable child with make pytest.
"""Only the real rename is decorated; the restore, locks and storage are real."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from pin_support import fingerprints
from publication_crash_barrier import Boundary
from publication_support import storage

from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.install_run import install_snapshot
from compute_ops.core.state.filesystem import native_filesystem

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path

    from restore_install_crash_world import Job

    from compute_ops.core.recovery.install_prompts import (
        AccountPrompt,
        ProgressPrompt,
        RestorePrompt,
        UncertaintyPrompt,
    )
    from compute_ops.providers.base.verified_account import VerifiedAccount

CLOCK: Final = 100


@dataclass(frozen=True, slots=True)
class Agree:
    """Consent to the restoration; acknowledge only a missing outgoing database."""

    gap: bool

    def restore(self, _: RestorePrompt) -> bool:
        """Accept the displayed restoration."""
        return True

    def uncertainty(self, _: UncertaintyPrompt) -> bool | None:
        """Acknowledge only the expected unreadable outgoing tree."""
        if self.gap:
            return True
        raise AssertionError

    def account_change(self, _: AccountPrompt) -> bool | None:
        """Fail: the accounts agree."""
        raise AssertionError

    def progress_loss(self, _: ProgressPrompt) -> bool | None:
        """Fail: no recovery is active."""
        raise AssertionError


class Untouchable:
    """Fail the child if a same-account restoration contacts the provider."""

    def verify(self, provider: str, expected: str) -> VerifiedAccount:
        """Never reached on the same-account path."""
        raise AssertionError(provider, expected)


def _now() -> int:
    return CLOCK


def run(root: Path, phase: str, job: Job, pipe: Connection) -> None:
    """Run in a spawned, isolated interpreter only; the barrier ends it."""
    cut = Boundary(root, phase, pipe, native_filesystem())
    media = storage(root.parent, replace(cut.native, rename=cut.rename))
    ports = InstallPorts(
        confirm=Agree(job.gap), accounts=Untouchable(), pins=fingerprints, clock=_now
    )
    install_snapshot(
        RestoreInput(root=root, source=job.source, scratch=job.scratch, storage=media),
        ports,
    )
