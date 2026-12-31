#!/usr/bin/env python3
# Release one unresolved creation attempt after a deliberate, verified negative.
"""Settlement never creates, deletes, retries or restores a provider resource."""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.confirmation import show
from compute_ops.core.recovery_permissions import ask, recovery_pending, require_answer
from compute_ops.core.release_question import ask_about, require_still
from compute_ops.core.settlement_session import paired
from compute_ops.core.state.attempt_settlement import release, stored_provider, view
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.dismissal import release_dismissed
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement_lock import settlement_writer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.settlement_session import Resolver
    from compute_ops.core.waiting import Waiting

_ID: Final = re.compile(r"[0-9a-fA-F]{32}")


class SettlementDeclinedError(Exception):
    """Raised when the operator did not agree to release the attempt."""

    def __init__(self) -> None:
        """Say plainly that the attempt is unchanged."""
        super().__init__("nothing was confirmed; the attempt stays unresolved")


@dataclass(frozen=True, slots=True)
class Request:
    """The local attempt to settle, how it is confirmed and how long to wait."""

    attempt_id: str
    confirmation: Confirmation
    waiting: Waiting


def settle_attempt(root: Path, resolve: Resolver, request: Request) -> None:
    """Release one unresolved attempt after an answer and a fresh, locked check.

    The stored provider selects the paired session; only reads reach it. No writer
    or transaction is held while asking; the account and target are rechecked after.
    The question shows the listed resources of that kind without a record, and any
    that it did not show refuses the answer. An instance also needs a complete
    negative for its label; no missing match shows that a volume was not created,
    so only the answer releases one.
    """
    attempt_id, confirmation = request.attempt_id, request.confirmation
    if not _ID.fullmatch(attempt_id):
        message = "Expected a 32-character hexadecimal attempt ID"
        raise StateError(message)
    recovering = recovery_pending(root)
    require_answer(confirmation, recovering=recovering)
    provider = stored_provider(root, attempt_id)
    session = paired(resolve, root, provider)
    access = session.access
    proof = require_proof(access.verify())
    seen = view(root, proof, attempt_id)
    attempt = seen.attempt
    asked = ask_about(session, proof, attempt)
    action = f"release attempt {attempt_id}"
    if not ask(action, asked.summary, confirmation, recovering=recovering):
        raise SettlementDeclinedError
    with settlement_writer(root, request.waiting) as owner:
        fresh = require_proof(access.verify())
        if view(owner.root, fresh, attempt_id) != seen:
            message = "The attempt or its installation changed; run it again"
            raise StateError(message)
        require_still(session, fresh, attempt, asked)
        if asked.held is None:
            release(owner, fresh, attempt, access.clock())
            return
        release_dismissed(owner, fresh, attempt, access.clock())
    if asked.kept is not None:
        show(asked.kept, confirmation.output)
