#!/usr/bin/env python3
# Choose and recheck the volume an instance would mount, without creating one.
"""Live reads decide fit, occupancy and proof level; a missing term refuses."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.rental_selection_capacity import (
    frozen,
    new_size,
    require_same,
    required_level,
)
from compute_ops.core.rental_selection_terms import volume_terms
from compute_ops.core.rental_selection_types import Refusal, VolumeChoice, refuse
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from compute_ops.core.rental_selection_basis import Basis
    from compute_ops.core.rental_selection_ports import VolumePorts
    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.core.state.rental import Attachment
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_quotes import Quote as Offer


def _live(
    ports: VolumePorts, ref: ResourceId, att: Attachment, offer: Offer, basis: Basis
) -> VolumeChoice:
    seen, name = ports.get_volume(ref), f"{ref.provider}:{ref.native_id}"
    if not isinstance(seen, ExactMatch) or seen.value.ref != ref:
        refuse(Refusal.VOLUME, f"volume {name} was not found or could not be verified")
    info = frozen(seen.value)
    users = info.attached_instances
    if users is None:
        refuse(Refusal.VOLUME, f"the attachments of volume {name} are unknown")
    if users:
        text = f"volume {name} is in use by {', '.join(u.native_id for u in users)}"
        refuse(Refusal.VOLUME, text)
    if att.existing and not ports.rents_existing:
        text = f"renting with existing volume {name} is not supported yet"
        refuse(Refusal.VOLUME, text)
    if not ports.volume_fits(info, offer):
        refuse(Refusal.VOLUME, f"volume {name} does not fit this instance offer")
    accepted = basis.accepted
    floor = accepted.level if accepted else None
    level = required_level(ports.verification_level(info), att, floor)
    if accepted is None:
        return VolumeChoice(level=level, attach=ref, offer=None, terms=None, info=info)
    return replace(accepted, attach=ref, info=info, level=level)


def _capacity(
    ports: VolumePorts,
    request: RentalSelection,
    att: Attachment,
    offer: Offer,
    basis: Basis,
) -> VolumeChoice:
    if not ports.new_volume_provable():
        why = "the instance listing is unread or an instance names no volumes plainly"
        refuse(Refusal.VOLUME, f"a new volume could not be shown free: {why}")
    size, accepted = new_size(request), basis.accepted
    prior = accepted.offer if accepted else None
    named = request.volume_offer if prior is None else prior.handle
    capacity = frozen(ports.quote_volume(offer, size, named))
    if capacity.provider != offer.provider or named not in (None, capacity.handle):
        refuse(Refusal.VOLUME, "the provider substituted a different capacity offer")
    if prior is not None:
        require_same("volume capacity offer", prior, capacity, basis.volatile)
    floor = accepted.level if accepted else None
    level = required_level(ports.verification_level(capacity), att, floor)
    terms = volume_terms(capacity, size, basis.currency)
    if accepted is not None and terms != accepted.terms:
        refuse(Refusal.CHANGED, "accepted volume rates or allocation changed")
    return VolumeChoice(
        level=level, attach=None, offer=capacity, terms=terms, info=None
    )


def volume_choice(
    ports: VolumePorts | None,
    request: RentalSelection,
    offer: Offer,
    basis: Basis,
    fresh: ResourceId | None,
) -> VolumeChoice | None:
    """Observe an existing or confirmed volume, or quote fresh capacity."""
    att = request.policy.attachment
    if att is None:
        return None
    if ports is None:
        refuse(Refusal.CAPABILITY, "no volume operations were supplied")
    ref = att.existing or fresh
    if ref is not None:
        return _live(ports, ref, att, offer, basis)
    return _capacity(ports, request, att, offer, basis)
