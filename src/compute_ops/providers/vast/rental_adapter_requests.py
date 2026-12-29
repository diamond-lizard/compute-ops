#!/usr/bin/env python3
# Build the exact Vast create calls for one durably revalidated order.
"""Pure and typed: canonical numbers only, nothing read from the wire."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.guest_path import is_requestable_mount_path
from compute_ops.core.instance_shape import VolumeAttachment, build_instance_shape
from compute_ops.core.native_ids import NativeIdError, native_number
from compute_ops.core.state.terms import InstanceTerms

if TYPE_CHECKING:
    from compute_ops.core.rent_orders import InstanceOrder
    from compute_ops.providers.base.identity import ResourceId


class OrderError(ValueError):
    """The order is not exactly what was accepted, so nothing is sent."""


@dataclass(frozen=True, slots=True)
class InstanceCall:
    """The one offer to accept and the exact request shape sent to it."""

    offer_id: int
    shape: dict[str, object]


def whole(text: str, what: str) -> int:
    """Return a canonical positive Vast number, or refuse; never a bool or alias."""
    try:
        value = native_number(text)
    except NativeIdError:
        value = 0
    if value <= 0:
        message = f"{what} is not one canonical positive Vast number"
        raise OrderError(message)
    return value


def _volume(ref: ResourceId, path: str) -> VolumeAttachment:
    if ref.provider != "vast" or not is_requestable_mount_path(path):
        message = "the attached volume or its mount is not a canonical Vast one"
        raise OrderError(message)
    return VolumeAttachment(path, whole(ref.native_id, "the volume"))


def instance_call(order: InstanceOrder) -> InstanceCall:
    """Check the order against the accepted plan, then shape the one create."""
    plan, attempt = order.plan, order.attempt
    ref, terms, held = plan.request.instance, attempt.quote.terms, order.volume
    kept = (ref.provider, ref.native_id) == ("vast", attempt.quote.handle)
    if not (kept and isinstance(terms, InstanceTerms) and order.image):
        message = "the instance order differs from the accepted terms"
        raise OrderError(message)
    request, att = plan.request, plan.policy.attachment
    same = terms.disk_gb == request.need.disk_gb and order.image == request.image
    if not same or (held is None) != (att is None):
        message = "the instance order differs from the accepted request"
        raise OrderError(message)
    attach = None if held is None or att is None else _volume(held, att.path)
    shape = build_instance_shape(order.image, terms.disk_gb, attempt.label, attach)
    return InstanceCall(whole(attempt.quote.handle, "the offer"), shape)
