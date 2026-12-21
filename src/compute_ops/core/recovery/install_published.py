#!/usr/bin/env python3
# Describe the outcomes after a snapshot may have been published; never run.
"""Each keeps the verified stage evidence; none claims the state is unchanged."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.install_kinds import NextStep
    from compute_ops.core.state.recovery import RestoreReceipt
    from compute_ops.core.state.restore_stage_types import StagedRestore
    from compute_ops.core.state.transactions import Stamp


@dataclass(frozen=True, slots=True, kw_only=True)
class Installed:
    """The snapshot is published; recovery remains active."""

    stamp: Stamp
    receipt: RestoreReceipt
    staged: StagedRestore
    next_step: NextStep


@dataclass(frozen=True, slots=True, kw_only=True)
class InstalledDisposalPending:
    """The snapshot is published; the superseded tree at ``stage`` is not disposed."""

    receipt: RestoreReceipt
    staged: StagedRestore
    stage: Path
    next_step: NextStep


@dataclass(frozen=True, slots=True, kw_only=True)
class PublicationUncertain:
    """The mapping is unknown; never report this as not installed."""

    reason: str
    path: Path
    receipt: RestoreReceipt
    staged: StagedRestore
