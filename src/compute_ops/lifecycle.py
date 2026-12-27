#!/usr/bin/env python3
# Import compute_ops.lifecycle to rent, destroy, adopt, settle, forget and pin.
"""Supported operations on rented resources and their records.

Each proves the account and takes and releases the state writer lock itself.
``adopt``, ``settle_attempt`` and ``record_host_key`` need an interactive
answer, as does ``forget`` with ``force``. ``rent``, ``destroy`` and ``forget``
also accept consent given in advance, except ``destroy`` and ``forget`` while a
recovery is pending; rent asks separately about outstanding charges and about
retrying.

Request types are in ``compute_ops.api_inputs``, results in
``compute_ops.api_outcomes`` and askers in ``compute_ops.api_interaction``.
"""

from compute_ops.api_destroy import DestroyPolicy, RunningWork, destroy
from compute_ops.api_forget import forget
from compute_ops.api_lifecycle import (
    adopt,
    record_host_key,
    rent,
    settle_attempt,
)
from compute_ops.core.state.deletion_types import DeleteBudget

__all__ = [
    "DeleteBudget",
    "DestroyPolicy",
    "RunningWork",
    "adopt",
    "destroy",
    "forget",
    "record_host_key",
    "rent",
    "settle_attempt",
]
