#!/usr/bin/env python3
# Build real failed rentals and scripted answers for retry-or-quit tests.
"""State, writer and account are real; only the provider and operator are scripted."""

import io
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from create_attempt_support import Lookup
from destroy_resume_support import KindPort
from fake_terminal import FakeTerminal
from fake_waiting import FakeClock, instant_waiting
from rental_recovery_support import drive, failed, original
from returned_listing_support import Listing, Volumes
from settle_attempt_support import Operator, access_to, status
from state_fixtures import viewed

from compute_ops.core.deletion_port import Sent
from compute_ops.core.retry_quit import Request, retry_or_quit
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.retry_quit_state import Ticket
from compute_ops.core.settlement_session import Session
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.release_evidence import Release, released_label
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.retry_quit_choice import Outcome
    from compute_ops.core.settlement_lookup import Lookup as Reader
    from compute_ops.providers.base.verified_account import VerifiedAccount


def forged(bound: Bound) -> Ticket:
    """Name the failed instance from durable state, as cleanup never earned it."""
    sql = "SELECT attempt_id, op_id, label FROM attempt WHERE kind = 'instance'"
    with viewed(bound.root) as db:
        attempt_id, op_id, label = db.execute(sql).fetchone()
    stamp = local_evidence(bound.root).observed
    return Ticket(attempt_id, op_id, label, bound.account.account_id, stamp)


def cleanup(bound: Bound, replies: list[Sent]) -> Ticket | None:
    """Run the original cleanup to its end and return the ticket it earned."""
    port, lookup = KindPort([Presence.LIVE], [*replies]), Lookup([CompleteNegative()])
    with failed(bound) as run:
        result, _ = drive(run, bound, lookup, port, original(run))
    return result.ticket


def earned(bound: Bound) -> Ticket:
    """Delete the fresh volume under the original wait and return its ticket."""
    ticket = cleanup(bound, [Sent(Reply.DELETED)])
    assert ticket is not None
    return ticket


def released(bound: Bound, ticket: Ticket) -> Release | None:
    """Read the permanent release evidence for the ticket's exact label."""
    provider = bound.account.provider
    with viewed(bound.root) as db:
        return released_label(db, provider, ResourceKind.INSTANCE, ticket.label)


def untouched(bound: Bound, ticket: Ticket) -> bool:
    """Say whether the attempt is still unclear and nothing was released."""
    still = status(bound.root, ticket.attempt_id) is AttemptStatus.UNCLEAR
    return still and released(bound, ticket) is None


@dataclass(slots=True)
class Scene:
    """One pending choice: the ticket, scripted provider and scripted operator."""

    bound: Bound
    ticket: Ticket
    lookup: Reader
    operator: Operator
    out: io.StringIO = field(default_factory=io.StringIO)
    clock: FakeClock = field(default_factory=FakeClock)
    proofs: tuple[VerifiedAccount, ...] = ()
    listing: Listing = field(default_factory=Listing)

    def terminal(self) -> Terminal:
        """Return a pretend terminal that asks this operator."""
        return Terminal(self.operator, self.out, FakeTerminal())

    def decide(self, terminal: Terminal | None = None) -> Outcome:
        """Offer the choice, never really waiting for the writer."""
        access, _ = access_to(self.bound, *self.proofs)
        asked = terminal or self.terminal()
        request = Request(self.ticket, instant_waiting(self.clock), asked)
        session = Session(access, self.lookup, self.listing, Volumes())
        return retry_or_quit(self.bound.root, lambda _: session, request)
