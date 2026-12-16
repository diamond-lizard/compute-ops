#!/usr/bin/env python3
# Carry out an agreed rental: fresh storage first, then the instance, one owner.
"""Nothing is built for the instance until the volume it needs is confirmed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.instance_creation import create_labelled_instance
from vast_engine.instance_shape import build_instance_shape
from vast_engine.rent_policy import policy_for
from vast_engine.rent_terms import volume_gb
from vast_engine.rental_start import begin_rental
from vast_engine.state.bindings import require_proof
from vast_engine.volume_attach import attachment_for
from vast_engine.volume_creation import create_labelled_volume
from vast_engine.volume_plan import creates_volume
from vast_engine.volume_provisioning import capacity_offer
from vast_engine.volume_reuse_check import require_reusable_here

if TYPE_CHECKING:
    from vast_engine.offers import Offer
    from vast_engine.rent_request import RentalRequest
    from vast_engine.rent_terms import RentalTerms
    from vast_engine.state.resources import Resource
    from vast_engine.state.terms import Quote
    from vast_engine.state_access import StateAccess
    from vast_engine.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class Fresh:
    """The storage to create first: its accepted terms, size and capacity offer."""

    quote: Quote
    size_gb: int
    capacity: int


def carry_out(
    client: VastClient,
    access: StateAccess,
    request: RentalRequest,
    terms: RentalTerms,
    offer: Offer,
) -> Resource:
    """Rent after agreement, under one writer and one operation throughout.

    The account is verified only now, after consent, and a missing proof
    refuses before anything is recorded or sent. A named volume to reuse is
    confirmed as this root's own, live and on the offer's machine, again before
    anything is recorded or sent. Reuse and no-volume rentals never create
    storage: their instance is dispatched first and its shape is built from the
    link that dispatch recorded.
    """
    proof = require_proof(access.verify())
    plan, path = request.volume_plan, request.mount_path
    policy = policy_for(plan, path, terms.settings, proof.provider)
    require_reusable_here(client, access, plan, offer.machine_id)
    fresh = fresh_storage(client, terms, offer, creates=creates_volume(plan.intent))
    first = terms.instance if fresh is None else fresh.quote
    with begin_rental(access, proof, policy, first) as run:
        if fresh is not None:
            create_labelled_volume(client, run, fresh.capacity, fresh.size_gb)
            run.dispatch(terms.instance)
        attachment = attachment_for(policy, run.attached())
        disk = request.requirement.disk_gb
        shape = build_instance_shape(request.image, disk, "", attachment)
        return create_labelled_instance(client, run, offer.offer_id, shape)


def fresh_storage(
    client: VastClient,
    terms: RentalTerms,
    offer: Offer,
    *,
    creates: bool,
) -> Fresh | None:
    """Choose the capacity the accepted terms were quoted for, before recording."""
    if not creates or terms.volume is None:
        return None
    size = volume_gb(terms.volume)
    capacity = capacity_offer(client, offer.machine_id, terms.volume.handle, size)
    return Fresh(terms.volume, size, capacity)
