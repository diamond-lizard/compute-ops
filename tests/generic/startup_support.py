#!/usr/bin/env python3
# Build disposable startup records with separate commit boundaries for make pytest.
"""Local evidence for a rental whose original bootstrap intent is durable."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from attempt_support import INSTANCE, POLICY, VOLUME, identified, prepared
from state_support import ACCOUNT, PrivateWriter, new_id, observed, staged

from compute_ops.core.state.bootstrap import record_ssh
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.database import change
from compute_ops.core.state.dispatch import record_dispatch, start_rental
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.pin_evidence import (
    PendingPin,
    PinFile,
    PinRequest,
    PinTarget,
)
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.core.state.rental import Rental

INSTANCE_ID: Final = ResourceId(ACCOUNT.provider, "0009")
VOLUME_ID: Final = ResourceId(ACCOUNT.provider, "0011")


@dataclass(frozen=True, slots=True)
class Startup:
    """Persist each fact independently on the original disposable database."""

    path: Path
    owner: PrivateWriter
    attempt_id: str
    target: PinTarget
    pending: PendingPin

    def write(self) -> AbstractContextManager[sqlite3.Connection]:
        """Open a fresh writer against the most recent observed revision."""
        return change(self.path, self.owner, observed(self.path), ACCOUNT)

    def ssh(self) -> None:
        """Persist the original successful SSH observation."""
        with self.write() as db:
            record_ssh(db, ACCOUNT, self.pending, 6)

    def pin(self) -> PinFile:
        """Persist the independently inspected bootstrap file."""
        file = PinFile(self.target, "SHA256:first")
        with self.write() as db:
            settle_pin(db, ACCOUNT, self.pending, file, 7)
        return file


def startup(directory: Path, policy: Rental = POLICY) -> Startup:
    """Create the requested attachment, instance and pending bootstrap."""
    path, owner, first = staged(directory)
    fresh = policy.attachment is not None and policy.attachment.existing is None
    request = prepared(VOLUME if fresh else INSTANCE)
    with change(path, owner, first, ACCOUNT) as db:
        attempt = start_rental(new_id(db), ACCOUNT, policy, request, 1)
    if fresh:
        disk = identified(attempt, VOLUME_ID.native_id, 2)
        record_result(path, owner, observed(path), ACCOUNT, disk)
        with change(path, owner, observed(path), ACCOUNT) as db:
            request = prepared(INSTANCE)
            attempt = record_dispatch(
                OperationIds(db, attempt.op_id), ACCOUNT, request, 3
            )
    created = identified(attempt, INSTANCE_ID.native_id, 4)
    instance = record_result(path, owner, observed(path), ACCOUNT, created)
    assert instance.slot is not None
    target = PinTarget(INSTANCE_ID, instance.slot, "example.invalid:22")
    intent = PinRequest(target, attempt_id=attempt.attempt_id)
    with change(path, owner, observed(path), ACCOUNT) as db:
        pending = begin_pin(db, ACCOUNT, intent, PinFile(target, None), 5)
    return Startup(path, owner, attempt.attempt_id, target, pending)
