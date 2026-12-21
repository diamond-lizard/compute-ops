#!/usr/bin/env python3
# Publish the staged restore and separate refused, published and unknown results.
"""Never retry an exchange; abandon only a stage proven unpublished."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_kinds import NextStep
from compute_ops.core.recovery.install_published import (
    Installed,
    InstalledDisposalPending,
    PublicationUncertain,
)
from compute_ops.core.recovery.install_stop import KEPT, StoppedError, kept
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.publication_abandon import abandon
from compute_ops.core.state.publication_restart import DisposalPendingError
from compute_ops.core.state.publication_switch import (
    UncertainPublicationError,
    commit_stage,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_results import InstallResult
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.publication_context import Storage
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.recovery import RestoreReceipt
    from compute_ops.core.state.restore_stage_types import StagedRestore


def _unpublished(
    job: Publication, staged: StagedRestore, cause: Exception
) -> StoppedError:
    """Remove the stage only if ownership is proven; otherwise name the residue."""
    try:
        abandon(job, staged.stage.token, staged.stage.inode)
        reason = f"Publication refused before the switch ({type(cause).__name__})"
    except StateError, OSError:
        reason = f"Publication failed before the switch; {KEPT}"
    return kept(job.guard.root, staged, reason)


def _commit(
    job: Publication, staged: StagedRestore, receipt: RestoreReceipt
) -> InstallResult:
    try:
        stamp = commit_stage(job, staged.stage, staged.evidence)
    except DisposalPendingError:
        return InstalledDisposalPending(
            receipt=receipt,
            staged=staged,
            stage=job.guard.root / staged.stage.name,
            next_step=NextStep.INSPECT_DISPOSAL,
        )
    except UncertainPublicationError:
        reason = "Publication outcome unknown; inspect the state directory before retry"
        return PublicationUncertain(
            reason=reason, path=job.guard.root, receipt=receipt, staged=staged
        )
    except (StateError, OSError) as error:
        raise _unpublished(job, staged, error) from error
    step = NextStep.ASSESS_RECOVERY
    return Installed(stamp=stamp, receipt=receipt, staged=staged, next_step=step)


def _switched(
    owner: WriterLock,
    storage: Storage,
    staged: StagedRestore,
    receipt: RestoreReceipt,
    done: list[InstallResult],
) -> None:
    with installation_guard(owner.root, exclusive=owner) as guard:
        try:
            job = storage.checked(guard)
        except (StateError, OSError) as error:
            raise kept(owner.root, staged, f"Cannot qualify storage; {KEPT}") from error
        done.append(_commit(job, staged, receipt))


def publish(
    owner: WriterLock,
    storage: Storage,
    staged: StagedRestore,
    receipt: RestoreReceipt,
) -> InstallResult:
    """Switch the stage in once; a known outcome survives a failed guard release."""
    done: list[InstallResult] = []
    try:
        _switched(owner, storage, staged, receipt, done)
    except (StateError, OSError) as error:
        if not done:
            reason = f"Cannot guard the state directory; {KEPT}"
            raise kept(owner.root, staged, reason) from error
    return done[0]
