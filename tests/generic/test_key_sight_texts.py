#!/usr/bin/env python3
# Check the key sentence where cleanup finds a target gone, and where a volume goes.
"""The session's proof decides for an instance; a volume text never varies."""

import io
from typing import TYPE_CHECKING

import pytest
from destroy_answers import LIVE
from destroy_records import instance
from destroy_resume_support import KindPort, resume, strand
from fake_terminal import FakeTerminal
from key_sight_support import previewed, sighted_as, turning
from port_support import Port, at
from resource_fixtures import adopted

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.destroy_gone import TargetGoneError
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.destroy_run import destroy
from compute_ops.core.forget_run import forget
from compute_ops.core.forgetting import ForgetDeclinedError
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import (
    RESTRICTED_KEY_WARNING,
    UNSEEN_INSTANCES_WARNING,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

GONE_TEXT = (
    "{kind} vast:{native} is no longer on the account; its record is kept. "
    "Discard it with 'compute-ops forget --{kind} vast:{native}'"
)


@pytest.mark.parametrize("sighted", [True, False], ids=["sighted", "unproven"])
def test_a_vanished_instance_is_reported_by_the_fresh_proof(
    installed_site: Site, *, sighted: bool
) -> None:
    instance(installed_site)
    access = turning(installed_site.bound, not sighted, sighted)
    preview = previewed(access, LIVE)
    port = Port([Presence.ABSENT])
    with pytest.raises(TargetGoneError) as caught:
        destroy(port, access, at(), preview, installed_site.plan())
    assert caught.value.sees_every_instance is sighted
    assert port.sent == []


@pytest.mark.parametrize("sighted", [True, False], ids=["sighted", "unproven"])
def test_a_resumed_instance_found_gone_warns_only_for_an_unproven_key(
    installed_site: Site, *, sighted: bool
) -> None:
    strand(installed_site, at(), tries=3, before=True)
    proof = sighted_as(installed_site.bound, sighted)
    (done,) = resume(installed_site, KindPort([Presence.ABSENT]), proof=proof)
    assert done.status is Status.GONE
    warning = "" if sighted else f". {UNSEEN_INSTANCES_WARNING}"
    assert done.detail == GONE_TEXT.format(kind="instance", native="9") + warning


@pytest.mark.parametrize("sighted", [True, False], ids=["sighted", "unproven"])
def test_a_resumed_volume_found_gone_keeps_its_text(
    installed_site: Site, *, sighted: bool
) -> None:
    goal = at("11", ResourceKind.VOLUME)
    strand(installed_site, goal, tries=3, before=True)
    proof = sighted_as(installed_site.bound, sighted)
    (done,) = resume(installed_site, KindPort([Presence.ABSENT]), proof=proof)
    assert done.status is Status.GONE
    assert done.detail == GONE_TEXT.format(kind="volume", native="11")


@pytest.mark.parametrize("sighted", [True, False], ids=["sighted", "unproven"])
def test_forgetting_a_volume_warns_whatever_the_key(
    installed_site: Site, *, sighted: bool
) -> None:
    adopted(installed_site.bound, "11", ResourceKind.VOLUME)
    access = turning(installed_site.bound, sighted)
    out = io.StringIO()
    said = Confirmation(ask=lambda _: "no", output=out, input_stream=FakeTerminal())
    goal = at("11", ResourceKind.VOLUME)
    with pytest.raises(ForgetDeclinedError):
        forget(Port([Presence.ABSENT]), access, goal, said)
    assert out.getvalue().count(RESTRICTED_KEY_WARNING) == 1
    assert UNSEEN_INSTANCES_WARNING not in out.getvalue()
