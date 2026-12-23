#!/usr/bin/env python3
# Check that a preview writes nothing and notices change, with make pytest.
"""A preview reads the guarded state, writes nothing and notices change."""

from typing import TYPE_CHECKING, override

import pytest
from destroy_answers import NOW
from destroy_records import instance
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

NO_START = ok('{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}')
STARTED = ok('{"instances": {"id": 9, "start_date": 1787000000.0}}')


def test_a_preview_writes_nothing(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    before = local_evidence(place.bound.root).observed
    instance_preview_for(
        scripted_client(ScriptedTransport([NO_START])), place.access, 9, NOW
    )
    assert local_evidence(place.bound.root).observed == before
    with viewed(place.bound.root) as db:
        assert len(recorded_all(db)) == 1


class ChangedDuringCharges(ScriptedTransport):
    """Change the recorded resources while the charges request is refused."""

    def __init__(self, place: Site) -> None:
        """Script the lookup, then the refusal that accompanies the change."""
        super().__init__([STARTED, refused(403, "no_permission", "denied")])
        self.place = place

    @override
    def send(self, request: HttpRequest) -> HttpResponse:
        """Record a volume before answering the second request."""
        if len(self.requests) == 1:
            adopted(self.place.bound, "77", ResourceKind.VOLUME)
        return super().send(request)


def test_a_change_during_a_failing_charges_read_refuses_it(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    transport = ChangedDuringCharges(place)
    with pytest.raises(StateError, match="changed while previewing"):
        instance_preview_for(scripted_client(transport), place.access, 9, NOW)
    assert transport.answers == []


def test_a_charges_failure_that_is_not_the_providers_still_refuses(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    client = scripted_client(ScriptedTransport([STARTED]))
    with pytest.raises(AssertionError, match="ran out of answers"):
        instance_preview_for(client, place.access, 9, NOW)


def test_local_facts_that_change_during_the_preview_refuse_it(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)

    def meanwhile(_: int) -> tuple[str, ...]:
        adopted(place.bound, "77", ResourceKind.VOLUME)
        return ()

    with pytest.raises(StateError, match="changed while previewing"):
        instance_preview_for(
            scripted_client(ScriptedTransport([NO_START])),
            place.access,
            9,
            NOW,
            running_work=meanwhile,
        )
