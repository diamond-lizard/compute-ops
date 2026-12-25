#!/usr/bin/env python3
# Imported by the two ways to release an attempt: the session and what it lists.
"""Only reads reach the provider, and no transaction is open while one runs."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.instance_names import qualified
from compute_ops.core.listed_without_record import listed_without_record
from compute_ops.core.reports.inventory_kinds import read_kind
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.listed_without_record import Unrecorded
    from compute_ops.core.reports.inventory_types import InstanceListing
    from compute_ops.core.settlement_lookup import Lookup
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount

_UNREAD: Final = "The instance listing could not be read completely"


@dataclass(frozen=True, slots=True)
class Session:
    """A read-only lookup and listing paired with the access that verifies them."""

    access: StateAccess
    lookup: Lookup
    listing: InstanceListing


type Resolver = Callable[[str], Session | None]


def paired(resolve: Resolver, root: Path, provider: str) -> Session:
    """Return the session for ``provider``, refusing one for other state."""
    session = resolve(provider)
    wanted = (root, provider)
    if session is None or (session.access.root, session.lookup.provider) != wanted:
        message = f"No paired read-only {provider} session is available"
        raise StateError(message)
    return session


def read_unrecorded(session: Session, proof: VerifiedAccount) -> Unrecorded | None:
    """Read the listing once; None says that it could not be read completely.

    ``proof`` is the freshly verified account of the session's connection.
    """
    found = read_kind(proof.provider, session.listing)
    if found.coverage is not Coverage.COMPLETE:
        return None
    with installation(session.access.root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        return listed_without_record(db, proof.provider, found.rows)


def listed_for_release(
    session: Session, proof: VerifiedAccount, kind: ResourceKind
) -> Unrecorded | None:
    """Read what a release question must show; a volume release shows nothing.

    Raises StateError if the listing cannot be read completely.
    """
    if kind is not ResourceKind.INSTANCE:
        return None
    if (found := read_unrecorded(session, proof)) is None:
        message = f"{_UNREAD}, so nothing was asked or released; run it again"
        raise StateError(message)
    return found


def require_shown(
    session: Session, proof: VerifiedAccount, shown: frozenset[ResourceId]
) -> None:
    """Refuse unless a fresh, complete listing holds nothing unrecorded but ``shown``.

    A shown instance which is no longer listed does not matter.
    """
    if (found := read_unrecorded(session, proof)) is None:
        message = f"{_UNREAD}, so nothing was released; run it again"
        raise StateError(message)
    if new := found.refs - shown:
        names = ", ".join(sorted(map(qualified, new)))
        message = (
            f"The instance listing now shows {names} without a local record, which "
            "the question did not show, so nothing was released. Releasing the "
            "attempt again shows it"
        )
        raise StateError(message)
