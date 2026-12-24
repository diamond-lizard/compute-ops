#!/usr/bin/env python3
# Release one unresolved creation attempt after a deliberate, verified negative.
"""Settlement never creates, deletes, retries or restores a provider resource."""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.confirmation import show
from compute_ops.core.recovery_permissions import ask, recovery_pending, require_answer
from compute_ops.core.settlement_lookup import weigh_release
from compute_ops.core.settlement_prompt import question
from compute_ops.core.state.attempt_settlement import release, stored_provider, view
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.dismissal import release_dismissed
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement_lock import settlement_writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.settlement_lookup import Lookup
    from compute_ops.core.state_access import StateAccess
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


@dataclass(frozen=True, slots=True)
class Session:
    """A read-only lookup paired with the account access that verifies it."""

    access: StateAccess
    lookup: Lookup


type Resolver = Callable[[str], Session | None]


def settle_attempt(root: Path, resolve: Resolver, request: Request) -> None:
    """Release one unresolved attempt after a fresh, locked, complete negative.

    The stored provider selects the paired session; only reads reach it. No writer
    or transaction is held while asking; the account and target are rechecked after.
    """
    attempt_id, confirmation = request.attempt_id, request.confirmation
    if not _ID.fullmatch(attempt_id):
        message = "Expected a 32-character hexadecimal attempt ID"
        raise StateError(message)
    recovering = recovery_pending(root)
    require_answer(confirmation, recovering=recovering)
    provider = stored_provider(root, attempt_id)
    session = resolve(provider)
    wanted = (root, provider)
    if session is None or (session.access.root, session.lookup.provider) != wanted:
        message = f"No paired read-only {provider} session is available"
        raise StateError(message)
    access, lookup = session.access, session.lookup
    seen = view(root, require_proof(access.verify()), attempt_id)
    attempt, command = seen.attempt, access.tool.command_name
    held = weigh_release(lookup, attempt, command)
    summary, kept = question(root, attempt, held, command)
    action = f"release attempt {attempt_id}"
    if not ask(action, summary, confirmation, recovering=recovering):
        raise SettlementDeclinedError
    with settlement_writer(root, request.waiting) as owner:
        fresh = require_proof(access.verify())
        if view(owner.root, fresh, attempt_id) != seen:
            message = "The attempt or its installation changed; run it again"
            raise StateError(message)
        now = weigh_release(lookup, attempt, command)
        # The answer covers exactly the candidate state that was shown, or none.
        if now is not None and (held is None or now.stands != held.stands):
            raise now
        if held is None:
            release(owner, fresh, attempt, access.clock())
            return
        release_dismissed(owner, fresh, attempt, access.clock())
    if kept is not None:
        show(kept, confirmation.output)
