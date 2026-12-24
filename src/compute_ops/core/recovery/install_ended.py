#!/usr/bin/env python3
# Look again into the backup for forgotten instances it holds as recorded gone.
"""Only a create about to be called lost is looked up, in the same verified backup."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_stop import refusing
from compute_ops.core.recovery.preflight_ended import ended_matches
from compute_ops.core.state.restore_snapshot_identity import (
    Admission,
    snapshot_identity,
)
from compute_ops.core.state.restore_stage_source import source_snapshot
from compute_ops.core.state.restore_verify import opened_backup
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_admit import Admitted
    from compute_ops.core.recovery.install_ports import RestoreInput
    from compute_ops.core.recovery.preflight_comparison import Comparison


def with_ended(
    request: RestoreInput, admitted: Admitted, found: Comparison
) -> Admitted:
    """Add which forgotten, missing creations the backup holds as recorded gone."""
    missing = [c.old for c in found.lost_creates if c.forgotten and c.found is None]
    if not missing:
        return admitted
    with (
        refusing(RefusalKind.UNSAFE_INPUT, request.source),
        opened_backup(request.source, request.scratch) as opened,
    ):
        if Admission(snapshot_identity(opened.manifest)) != admitted.admission:
            message = "The backup changed while it was checked; run it again"
            raise StateError(message)
        with source_snapshot(opened) as db:
            return replace(admitted, ended=ended_matches(db, missing))
