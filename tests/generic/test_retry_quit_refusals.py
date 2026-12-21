#!/usr/bin/env python3
# Check that retry-or-quit refuses without touching state, with make pytest.
"""A held writer, a ticket for anything else or a surviving volume stops it first."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from retry_quit_support import Scene, cleanup, earned, forged, untouched
from settle_attempt_support import FakeLookup, Operator

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.settlement_lookup import Observed

CLEAN: list[Observed] = [CompleteNegative()]
WRONG = {
    "label": lambda t: replace(t, label="someone-else"),
    "account": lambda t: replace(t, account_id="another-account"),
    "operation": lambda t: replace(t, op_id="0" * 32),
    "installation": lambda t: replace(t, issued=replace(t.issued, installation_id="x")),
    "later state": lambda t: replace(t, issued=replace(t.issued, revision=10**9)),
    "earlier state": lambda t: replace(t, issued=replace(t.issued, revision=0)),
}
VOLUMES = [
    ([Sent(Reply.IN_USE)] * 3, "in use"),
    ([Sent(Reply.REFUSED)], "pending cleanup"),
]


def test_cleanup_binds_its_ticket_to_the_exact_failed_attempt(
    installed_bound: Bound,
) -> None:
    ticket = earned(installed_bound)
    assert forged(installed_bound) == ticket


def test_a_held_writer_is_refused_before_any_read_or_question(
    installed_bound: Bound,
) -> None:
    lookup = FakeLookup(CLEAN)
    scene = Scene(installed_bound, earned(installed_bound), lookup, Operator("retry"))
    with writer(installed_bound.root), pytest.raises(WriterBusyError):
        scene.decide()
    assert (scene.operator.asked, lookup.calls, scene.out.getvalue()) == (0, [], "")
    assert untouched(installed_bound, scene.ticket)


@pytest.mark.parametrize("name", list(WRONG))
def test_a_ticket_for_anything_else_is_refused_first(
    installed_bound: Bound, name: str
) -> None:
    lookup = FakeLookup(CLEAN)
    ticket = WRONG[name](earned(installed_bound))
    scene = Scene(installed_bound, ticket, lookup, Operator("retry"))
    with pytest.raises(StateError, match="This choice was earned"):
        scene.decide()
    assert (scene.operator.asked, lookup.calls) == (0, [])
    assert untouched(installed_bound, ticket)


def test_an_account_that_changed_while_asking_is_refused(
    installed_bound: Bound,
) -> None:
    lookup = FakeLookup(CLEAN)
    scene = Scene(installed_bound, earned(installed_bound), lookup, Operator("quit"))
    other = replace(installed_bound.account, account_id="another-account")
    scene.proofs = (installed_bound.account, other)
    with pytest.raises(StateError, match="Account binding mismatch"):
        scene.decide()
    assert lookup.calls == []
    assert untouched(installed_bound, scene.ticket)


@pytest.mark.parametrize(("replies", "message"), VOLUMES, ids=["exhausted", "refused"])
def test_a_surviving_volume_earns_nothing_and_blocks_a_forged_ticket(
    installed_bound: Bound, replies: list[Sent], message: str
) -> None:
    assert cleanup(installed_bound, replies) is None
    lookup = FakeLookup(CLEAN)
    scene = Scene(installed_bound, forged(installed_bound), lookup, Operator("quit"))
    with pytest.raises(StateError, match=message):
        scene.decide()
    assert (scene.operator.asked, lookup.calls) == (0, [])
    assert untouched(installed_bound, scene.ticket)
