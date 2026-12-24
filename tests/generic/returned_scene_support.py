#!/usr/bin/env python3
# Arrange manual pasts, rental scenes and state reads for returned instance tests.
"""Pasts come from production writes on real state; only listings are scripted."""

from typing import TYPE_CHECKING

from rent_preview_support import Scene
from resource_fixtures import destroyed, live
from returned_adoption_support import delete_asked, manual_record, vanished
from returned_listing_support import Listing
from state_fixtures import viewed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.returned_instances import returned_instances
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from destroy_support import Site
    from returned_listing_support import Answer

    from compute_ops.core.state.returned_value import Returned


def deleted_record(place: Site) -> str:
    """Destroy a manual record of instance 9 and return its label."""
    record = manual_record(place)
    destroyed(place.bound, live(record))
    with writer(place.bound.root) as owner:
        dispose(owner, place.bound.account, record.target.identity, 30)
    return record.target.label


def gone_record(place: Site) -> str:
    """Leave a manual record whose deletion found the instance gone."""
    record = manual_record(place)
    delete_asked(place, record)
    vanished(place, record)
    return record.target.label


def scene_for(place: Site, *answers: Answer) -> Scene:
    """Build a rent scene whose listing answers these in turn."""
    scene = Scene(place.access, place.bound.account)
    scene.listing = Listing(list(answers))
    return scene


def found(place: Site, *rows: tuple[str, str | None]) -> tuple[Returned, ...]:
    """Name the returned instances among these listed IDs and labels."""
    listed = [(ResourceId("vast", native), label) for native, label in rows]
    with viewed(place.bound.root) as db:
        return returned_instances(db, "vast", listed)
