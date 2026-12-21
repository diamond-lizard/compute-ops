#!/usr/bin/env python3
# Capture the destination and stage the verified backup under the writer.
"""Stage with the checked manifest route; the receipt carries every account change."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_kinds import Difference, RefusalKind
from compute_ops.core.recovery.install_results import Changed
from compute_ops.core.recovery.install_stop import StoppedError, refusing
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.restore_destination import capture_destination
from compute_ops.core.state.restore_separation import require_separate_active
from compute_ops.core.state.restore_stage import (
    RestoreRequest,
    StagedRestore,
    stage_restore,
)

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_admit import Admitted
    from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
    from compute_ops.core.recovery.install_view import Seen
    from compute_ops.core.recovery.preflight_types import Outgoing
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.publication_context import Destination, Storage
    from compute_ops.core.state.recovery import RestoreReceipt


@dataclass(frozen=True, slots=True, kw_only=True)
class Planned:
    """The admission, receipt and destination the stage is built from."""

    admitted: Admitted
    receipt: RestoreReceipt
    destination: Destination


def destination(
    owner: WriterLock, storage: Storage, seen: Seen, fresh: Outgoing
) -> Destination:
    """Capture the outgoing mapping and require it to equal the shown one."""
    stamp = fresh.exposure.stamp
    shown = seen.uninspected if stamp is None else None
    with installation_guard(owner.root, exclusive=owner, prepare=True) as guard:
        require_separate_active(guard, storage)
        place = capture_destination(guard, stamp, acknowledged=shown)
    if seen.destination is not None and place != seen.destination:
        raise StoppedError(Changed(difference=Difference.DESTINATION, comparison=None))
    return place


def stage(
    owner: WriterLock,
    storage: Storage,
    request: RestoreInput,
    ports: InstallPorts,
    planned: Planned,
) -> StagedRestore:
    """Stage the backup; any refusal here leaves the active tree unchanged."""
    asked = RestoreRequest(
        proof=None,
        receipt=planned.receipt,
        destination=planned.destination,
        reader=ports.pins,
        admission=planned.admitted.admission,
    )
    with refusing(RefusalKind.STAGING, request.source):
        return stage_restore(owner, storage, request.source, request.scratch, asked)
