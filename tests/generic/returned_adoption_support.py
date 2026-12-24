#!/usr/bin/env python3
# Leave instance 9 let go of by this state, one way per builder.
"""Every past comes from production writes on real state; none is inserted by SQL."""

from typing import TYPE_CHECKING

from destroy_records import instance
from report_issue_support import released
from resource_fixtures import absent, adopted, destroyed, live
from state_fixtures import committed
from state_support import new_id

from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.delete_intent import Consent, authorize_delete
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.state.resources import Resource

IDENTITY = ResourceId("vast", "9")


def vanished(place: Site, found: Resource) -> None:
    """Record that a complete listing no longer showed this instance."""
    absent(place.bound, live(found), 20)


def manual_record(place: Site) -> Resource:
    """Record instance 9 as adopted by hand."""
    return adopted(place.bound, "9", ResourceKind.INSTANCE)


def delete_asked(place: Site, found: Resource) -> None:
    """Open an explicit deletion of this instance without sending anything."""
    bound = place.bound
    consent = Consent(live(found), DeleteBudget(2, 5), confirmed=True)
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        authorize_delete(new_id(db), bound.account, consent, 10)


def rental_gone(place: Site) -> str:
    """Leave a rental's record whose instance was recorded as gone."""
    found = instance(place)
    vanished(place, found)
    return found.target.label


def manual_gone(place: Site) -> str:
    """Leave a manual record whose deletion found the instance gone."""
    found = manual_record(place)
    delete_asked(place, found)
    vanished(place, found)
    return found.target.label


def _finish_pin(place: Site) -> None:
    bound = place.bound
    with writer(bound.root) as owner:
        dispose(owner, bound.account, IDENTITY, 30)


def deleted(place: Site) -> str:
    """Destroy a rental instance, finishing the removal of its pin slot."""
    found = instance(place)
    destroyed(place.bound, live(found))
    _finish_pin(place)
    return found.target.label


def forgotten(place: Site, *, unseen: bool = False) -> str:
    """Forget a rental instance, seen or not."""
    found = instance(place, unseen=unseen)
    absent(place.bound, live(found), 20, forget=True)
    _finish_pin(place)
    return found.target.label


def forgotten_unseen(place: Site) -> str:
    """Forget a rental instance which no read has shown."""
    return forgotten(place, unseen=True)


def release(place: Site) -> str:
    """Release a rental attempt never recorded, then end its failed rental."""
    attempt = released(place.bound.root)
    bound = place.bound
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        recover_rental(db, bound.account, attempt.op_id, 4)
    return attempt.label
