#!/usr/bin/env python3
# Settle a failed instance after cleanup by an explicit retry-or-quit answer.
"""Release only; it never creates, deletes, reconnects or authorizes any spend."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.key_sight import require_sight_kept
from compute_ops.core.listed_without_record import UNREAD_NOTE
from compute_ops.core.retry_quit_choice import (
    Outcome,
    Terminal,
    choose,
    describe,
    settled,
    unresolved,
)
from compute_ops.core.retry_quit_state import inspect, recheck
from compute_ops.core.settlement_lookup import require_negative
from compute_ops.core.settlement_session import paired, read_unrecorded, require_shown
from compute_ops.core.state.attempt_settlement import release_as, stored_provider
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.settlement_lock import settlement_writer
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY, ToolIdentity
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import key_warning

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.retry_quit_state import Ticket
    from compute_ops.core.settlement_session import Resolver
    from compute_ops.core.waiting import Waiting


@dataclass(frozen=True, slots=True)
class Request:
    """The ticket cleanup earned, the writer wait, who answers and the tool."""

    ticket: Ticket
    waiting: Waiting
    terminal: Terminal = field(default_factory=Terminal)
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY


def require_idle(root: Path) -> None:
    """Refuse at once, never waiting, while any writer still holds the state."""
    try:
        with writer(root):
            return
    except WriterBusyError as error:
        message = (
            "A writer still holds the state, so nothing was asked or released; "
            "finish that run, then choose again"
        )
        raise WriterBusyError(message) from error


def retry_or_quit(root: Path, resolve: Resolver, request: Request) -> Outcome:
    """Ask after cleanup, then release only after a locked, complete negative.

    Nothing is asked, held or read unless somebody can answer. No writer is held
    while asking; the state is rechecked after, and the label read under the lock.
    The question lists the instances without a record, and any that it did not
    show refuses the answer. Unless the key is shown to see every instance, it
    ends with a warning that one may exist unlisted.
    """
    ticket, command = request.ticket, request.tool.command_name
    terminal = request.terminal
    if not terminal.interactive:
        return unresolved(ticket, command)
    require_idle(root)
    provider = stored_provider(root, ticket.attempt_id)
    session = paired(resolve, root, provider)
    access, lookup = session.access, session.lookup
    proof = require_proof(access.verify())
    before = inspect(root, proof, ticket)
    attempt = before[0].attempt
    shown = read_unrecorded(session, proof)
    listed = UNREAD_NOTE if shown is None else shown.text
    sighted = proof.sees_every_instance
    warning = key_warning(ResourceKind.INSTANCE, sees_every_instance=sighted)
    parts = (describe(attempt), listed, warning)
    reason = choose(terminal, "\n".join(filter(None, parts)))
    if reason is None:
        return unresolved(ticket, command)
    with settlement_writer(root, request.waiting) as owner:
        fresh = require_proof(access.verify())
        recheck(owner, fresh, ticket, before)
        require_sight_kept(ResourceKind.INSTANCE, asked=sighted, proof=fresh)
        require_negative(lookup, attempt, command)
        named = frozenset() if shown is None else shown.refs
        require_shown(session, fresh, named)
        release_as(owner, Decision(before[1], fresh, access.clock()), attempt, reason)
    return settled(reason, attempt, fresh.account_id)
