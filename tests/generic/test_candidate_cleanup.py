#!/usr/bin/env python3
# Check that a standing candidate keeps the rental's own volume, with make pytest.
"""The candidate is read again before every try while the instance is unknown."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup
from destroy_resume_support import KindPort
from rental_recovery_support import drive, failed, original, tries

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from candidate_support import Held
    from state_fixtures import Bound

NONE = CompleteNegative()


@pytest.mark.parametrize(
    ("held", "said"),
    [
        (ExactMatch("other"), "is live with a different label"),
        (ExactMatch(None), "is live with no label"),
        (Inconclusive.FAILED_READ, "could not be read"),
    ],
)
def test_a_standing_candidate_keeps_the_volume(
    installed_bound: Bound, held: Held, said: str
) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    lookup = Lookup([NONE], held=[held])
    with failed(installed_bound) as run:
        run.unclear("77")
        result, _ = drive(run, installed_bound, lookup, port, original(run))
    assert tries(installed_bound) == []
    assert any(f"instance vast:77 {said}" in r.detail for r in result.results)
    assert any("unproven candidate vast:77" in r.detail for r in result.resources)


def test_the_candidate_is_reread_before_another_try(installed_bound: Bound) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.IN_USE), Sent(Reply.DELETED)])
    lookup = Lookup([NONE], held=[NONE, NONE, ExactMatch("other")])
    with failed(installed_bound) as run:
        run.unclear("77")
        drive(run, installed_bound, lookup, port, original(run))
    assert [kind for kind, _, _ in tries(installed_bound)] == ["volume"]


def test_an_absent_candidate_lets_the_volume_go(installed_bound: Bound) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    lookup = Lookup([NONE])
    with failed(installed_bound) as run:
        run.unclear("77")
        result, _ = drive(run, installed_bound, lookup, port, original(run))
    assert [(kind, reply) for kind, _, reply in tries(installed_bound)] == [
        ("volume", "deleted")
    ]
    assert result.ticket is not None
    assert lookup.reads
