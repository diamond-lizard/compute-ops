#!/usr/bin/env python3
# Release one unresolved creation attempt after a deliberate, verified negative.
"""Settlement never creates, deletes, retries or restores a provider resource."""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.confirmation import confirmed, is_interactive
from compute_ops.core.settlement_lookup import require_negative
from compute_ops.core.state.attempt_settlement import release, stored_provider, view
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement_lock import settlement_writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.settlement_lookup import Lookup
    from compute_ops.core.state.attempts import Attempt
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


def _describe(attempt: Attempt) -> str:
    """Say what releasing means, including the risk that remains."""
    kind = attempt.quote.kind.value
    return (
        f"Release {attempt.status.value} {kind} attempt {attempt.attempt_id} "
        f"(label {attempt.label}). {attempt.provider} lists no such {kind} now, "
        f"but its request may still succeed later and bill. Nothing is destroyed."
    )


def settle_attempt(root: Path, resolve: Resolver, request: Request) -> None:
    """Release one unresolved attempt after a fresh, locked, complete negative.

    The stored provider selects the paired session; only reads reach it. No writer
    or transaction is held while asking; the account and target are rechecked after.
    """
    attempt_id, confirmation = request.attempt_id, request.confirmation
    if not _ID.fullmatch(attempt_id):
        message = "Expected a 32-character hexadecimal attempt ID"
        raise StateError(message)
    if confirmation.given_in_advance or not is_interactive(confirmation.input_stream):
        message = "Settling an attempt needs an interactive answer, not advance consent"
        raise StateError(message)
    provider = stored_provider(root, attempt_id)
    session = resolve(provider)
    wanted = (root, provider)
    if session is None or (session.access.root, session.lookup.provider) != wanted:
        message = f"No paired read-only {provider} session is available"
        raise StateError(message)
    access, lookup = session.access, session.lookup
    seen = view(root, require_proof(access.verify()), attempt_id)
    attempt, command = seen.attempt, access.tool.command_name
    require_negative(lookup, attempt.quote.kind, attempt.label, command)
    if not confirmed(f"release attempt {attempt_id}", _describe(attempt), confirmation):
        raise SettlementDeclinedError
    with settlement_writer(root, request.waiting) as owner:
        fresh = require_proof(access.verify())
        if view(owner.root, fresh, attempt_id) != seen:
            message = "The attempt or its installation changed; run it again"
            raise StateError(message)
        require_negative(lookup, attempt.quote.kind, attempt.label, command)
        release(owner, fresh, attempt, access.clock())
