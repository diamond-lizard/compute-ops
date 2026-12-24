#!/usr/bin/env python3
# Record that startup reads have shown the instance this rental created.
"""The first read that returns the instance counts, with or without an endpoint."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.state.sightings import record_sighting
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget

# Wait for an instance's endpoint; the callable is told of each read returning it.
type Locate = Callable[[Resource, Callable[[], None], Waiting], SshTarget]


@dataclass(slots=True)
class _FirstSight:
    """Commit the sighting once; after that, a call opens no step."""

    run: RentalRun
    instance: ResourceId
    recorded: bool = False

    def __call__(self) -> None:
        """Record the read unless it is already committed; failures propagate."""
        if self.recorded:
            return
        at = self.run.clock()
        with self.run.step(at) as db:
            record_sighting(db, self.instance, ResourceKind.INSTANCE, at)
        self.recorded = True


def sighting(
    run: RentalRun, locate: Locate, resource: Resource
) -> Callable[[Waiting], SshTarget]:
    """Bind the endpoint wait to this run, so that its reads are recorded."""
    return partial(locate, resource, _FirstSight(run, resource.target.identity))
