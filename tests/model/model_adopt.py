#!/usr/bin/env python3
# Let resources appear from outside and adopt them through the real service.
"""Adoption ends any cleanup consent on the resource in the model."""

from typing import TYPE_CHECKING
from uuid import uuid4

from model_delete import interactive
from model_refusals import REFUSALS, refused

from compute_ops.core.adopt import adopt
from compute_ops.core.adoption_types import Adoption, AdoptRequest
from compute_ops.core.labels import tool_label
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from model_site import Site


def external(site: Site, kind: ResourceKind) -> None:
    """Let a resource with a tool label exist which no rental here created."""
    label = tool_label("compute_ops", uuid4().hex)
    site.ledger.preexisting.add(site.world.make(kind, label))


def adopt_one(site: Site, pick: int) -> None:
    """Adopt one shown resource at the prompt."""
    keys = site.world.visible()
    key = keys[pick % len(keys)]
    label = site.world.live[key]
    request = AdoptRequest(ResourceKind(key[0]), ResourceId("vast", key[1]))
    try:
        adopt(Adoption(site.access, site.world, interactive()), request)
    except REFUSALS as error:
        refused(site, "adopt", error)
        return
    site.note("adopted in recovery" if site.ledger.recovering else "adopted")
    site.ledger.retained(key, label)
    volume = site.world.attached.get(key)
    if site.ledger.recovering or volume is None:
        return
    if volume not in site.ledger.preexisting:
        site.ledger.kept(volume)
