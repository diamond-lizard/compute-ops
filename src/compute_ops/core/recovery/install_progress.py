#!/usr/bin/env python3
# Read the local resolutions recorded under an outgoing recovery; imported, never run.
"""One guarded read; the revision must still be the one the caller displayed."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.install_disclosure import Intervention
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.transactions import Stamp

_ROWS: Final = (
    "SELECT revision, action, provider, kind, native_id, attempt_id, op_id, at "
    "FROM restoration_action WHERE installation_id = ? ORDER BY revision"
)


def read_interventions(owner: WriterLock, expected: Stamp) -> tuple[Intervention, ...]:
    """Return the recorded resolutions of the current installation's recovery."""
    with (
        installation_guard(owner.root) as guard,
        guarded_installation(guard) as tree,
        snapshot(tree) as db,
    ):
        if stamp(db) != expected:
            message = "Outgoing recovery changed while it was inspected"
            raise StateError(message)
        rows = db.execute(_ROWS, (expected.installation_id,)).fetchall()
    return tuple(
        Intervention(
            revision=row[0],
            action=Action(row[1]),
            provider=row[2],
            kind=ResourceKind(row[3]),
            native_id=row[4],
            attempt_id=row[5],
            op_id=row[6],
            at=row[7],
        )
        for row in rows
    )
