#!/usr/bin/env python3
# Check that a mutating label lookup earns no negative, with make pytest.
"""A callback that writes real state under the borrowed writer is refused."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from candidate_support import Candidates
from destroy_resume_support import KindPort
from operation_support import update
from rental_recovery_support import failed, original, tries
from retry_quit_support import cleanup

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Target
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


def touch(run: RentalRun) -> None:
    """Commit a real local change under the run's borrowed writer."""
    with update(run.owner) as db:
        db.execute("UPDATE attempt SET changed_at = changed_at")


@dataclass(slots=True)
class Mutating(Candidates):
    """A true negative that first writes real state through the run's writer."""

    run: RentalRun
    on: int
    asked: list[tuple[ResourceKind, str]] = field(default_factory=list)

    def observe(
        self, kind: ResourceKind, label: str, _machine_id: int | None = None
    ) -> LookupResult[Target]:
        """Record the read and, on the chosen one, commit a local change."""
        self.asked.append((kind, label))
        if len(self.asked) == self.on:
            touch(self.run)
        return CompleteNegative()


@pytest.mark.parametrize(
    ("on", "sent"),
    [(1, 0), (2, 0), (3, 1)],
    ids=["intent", "debit revalidation", "final label"],
)
def test_a_lookup_that_changes_local_state_never_stands_as_a_negative(
    installed_bound: Bound, on: int, sent: int
) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    with failed(installed_bound) as run:
        lookup = Mutating(run, on)
        resolved = Resolved(port, installed_bound.account)
        with pytest.raises(StateError, match="changed during the label lookup"):
            cleanup_rental(
                run, lookup, resolved, lambda _: None, original=original(run)
            )
    assert (len(lookup.asked), len(port.sends)) == (on, sent)
    assert len({label for _, label in lookup.asked}) == 1
    assert len(tries(installed_bound)) == sent


def test_an_untouched_state_still_earns_the_ticket(installed_bound: Bound) -> None:
    assert cleanup(installed_bound, [Sent(Reply.DELETED)]) is not None
