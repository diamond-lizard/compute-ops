#!/usr/bin/env python3
# Check the consent and the kind forced forgetting accepts, and recovery.
"""Real state; only the provider wire and the operator are scripted."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING, Never

import pytest
from destroy_answers import EMPTY
from destroy_ledger import recorded
from destroy_records import instance
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from forget_support import agreed, answered
from recovery_execution_support import actions
from recovery_permissions_support import gated, restored_kind
from resource_fixtures import adopted

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.deletion_port import Target
from compute_ops.core.forget_forced import forget_forced
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.forget_listing import VastForgetPort

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def forced(
    place: Site,
    consent: Confirmation,
    wire: ScriptedTransport,
    kind: ResourceKind = ResourceKind.INSTANCE,
    native: str = "9",
) -> list[str]:
    """Force forgetting one target against a scripted provider."""
    port = VastForgetPort(scripted_client(wire))
    target = Target(ResourceId("vast", native), kind)
    return forget_forced(port, place.access, target, consent)


def _untouched() -> Never:
    message = "The account was looked up although consent was refused"
    raise AssertionError(message)


@pytest.mark.parametrize(
    "consent",
    [agreed(), Confirmation(ask=lambda _: "yes", input_stream=io.StringIO())],
    ids=["advance", "no terminal"],
)
def test_only_a_terminal_answer_counts_before_anything_is_looked_up(
    tmp_path: Path, consent: Confirmation
) -> None:
    place = site(tmp_path)
    instance(place)
    unread = replace(place, access=replace(place.access, verify=_untouched))
    with pytest.raises(StateError, match="interactive answer"):
        forced(unread, consent, ScriptedTransport([]))
    assert recorded(place) == (("instance", "9"),)


def test_a_volume_is_refused_without_offering_force(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "11", ResourceKind.VOLUME)
    wire = ScriptedTransport([])
    with pytest.raises(StateError) as refused:
        forced(place, answered(), wire, ResourceKind.VOLUME, "11")
    assert "--force" not in str(refused.value)
    assert recorded(place) == (("volume", "11"),)


def test_recovery_audits_the_forced_forget_and_stays_gated(tmp_path: Path) -> None:
    place = restored_kind(tmp_path, ResourceKind.INSTANCE)
    forced(place, answered(), ScriptedTransport([EMPTY, EMPTY]))
    assert recorded(place) == ()
    assert "forget" in actions(place.bound.root)
    assert gated(place)
