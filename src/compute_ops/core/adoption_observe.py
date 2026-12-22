#!/usr/bin/env python3
# Observe one live target read-only, before and again after the operator agrees.
"""The port is only ever read; no SQL transaction or grant is held across it.

The second reading runs while the caller owns the writer lock, which is
intentional; only the lock is held, never a transaction or a spending grant.
"""

from typing import TYPE_CHECKING

from compute_ops.core.adoption_match import read_target, require_unique
from compute_ops.core.adoption_types import Evidence
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.adoption_types import AdoptionPort, AdoptRequest


def observe(port: AdoptionPort, request: AdoptRequest) -> Evidence:
    """Return the named target, its unique label and the charges it shows.

    Refuses a provider other than the account's, a different kind or ID, a
    missing label, a duplicate of the label and any inconclusive reading.
    """
    if request.identity.provider != port.provider:
        message = f"{request.qualified} does not belong to {port.provider}"
        raise StateError(message)
    kind, native = request.kind, request.identity.native_id
    target = read_target(port.find(kind, native), request)
    require_unique(target, port.find_label(kind, target.label))
    return Evidence(target, port.exposure(kind, native))
