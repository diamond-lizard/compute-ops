#!/usr/bin/env python3
# Record that startup reads have shown the instance this rental created.
"""The first read that returns the instance counts; each passes on its terms."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Protocol

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.sightings import record_sighting
from compute_ops.core.state.unseen_instances import unseen_instance
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.reported_terms import Report, ReportedTerms
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget


class Sight(Protocol):
    """Told of each read returning the instance; ``recorded`` once it was seen."""

    recorded: bool

    def __call__(self) -> None:
        """Record that a read returned the instance."""

    def report(self, reported: ReportedTerms, /) -> None:
        """Pass on the terms that read reported; never raises."""


# Wait for an instance's endpoint; the sight is told of each read returning it.
type Locate = Callable[[Resource, Sight, Waiting], SshTarget]


@dataclass(slots=True)
class _FirstSight:
    """Commit the sighting once; after that, a call opens no step."""

    run: RentalRun
    instance: ResourceId
    report: Report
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
    run: RentalRun, locate: Locate, resource: Resource, report: Report
) -> Callable[[Waiting], SshTarget]:
    """Bind the endpoint wait to this run, so that its reads are recorded."""
    identity = resource.target.identity
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        seen = unseen_instance(db, identity, ResourceKind.INSTANCE) is None
    return partial(locate, resource, _FirstSight(run, identity, report, seen))
