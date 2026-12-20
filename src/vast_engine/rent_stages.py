#!/usr/bin/env python3
# Carry out an agreed rental: fresh storage first, then the instance, one owner.
"""Nothing is built for the instance until the volume it needs is confirmed."""

from typing import TYPE_CHECKING

from vast_engine.instance_creation import create_labelled_instance
from vast_engine.instance_names import qualified
from vast_engine.instance_shape import build_instance_shape
from vast_engine.rent_checks import first_quote, revalidate
from vast_engine.rent_live import recheck_offer
from vast_engine.rent_policy import policy_for
from vast_engine.rental_start import begin_rental
from vast_engine.state.bindings import require_proof
from vast_engine.volume_attach import attachment_for
from vast_engine.volume_creation import create_labelled_volume
from vast_engine.volume_plan import creates_volume
from vast_engine.volume_reuse_check import require_reusable_here

if TYPE_CHECKING:
    from vast_engine.offers import Offer
    from vast_engine.rent_checks import Fresh
    from vast_engine.rent_request import RentalRequest
    from vast_engine.rent_terms import RentalTerms
    from vast_engine.state.resources import Resource
    from vast_engine.state_access import StateAccess
    from vast_engine.vast_client import VastClient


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
    anything is recorded or sent. Under the writer, and before each creation is
    dispatched, the live offer or capacity is checked against the accepted
    terms: a difference refuses and nothing further is sent. Reuse and
    no-volume rentals never create storage: their instance is dispatched first
    and its shape is built from the link that dispatch recorded.
    """
    proof = require_proof(access.verify())
    plan, path = request.volume_plan, request.mount_path
    policy = policy_for(
        plan, path, terms.settings, proof.provider, access.tool.label_prefix
    )
    require_reusable_here(client, access, plan, offer.machine_id)
    creates = creates_volume(plan.intent)

    def check() -> Fresh | None:
        """Revalidate the first creation once the writer is held."""
        return revalidate(client, request, terms, offer.machine_id, creates=creates)

    first = first_quote(terms, creates=creates)
    with begin_rental(access, proof, policy, first, check) as (run, fresh):
        if fresh is not None:
            made = create_labelled_volume(client, run, fresh.capacity, fresh.size_gb)
            kept = qualified(made.target.identity)
            recheck_offer(client, request, terms, kept)
            run.dispatch(terms.instance)
        attachment = attachment_for(policy, run.attached())
        disk = request.requirement.disk_gb
        shape = build_instance_shape(request.image, disk, "", attachment)
        return create_labelled_instance(client, run, offer.offer_id, shape)
