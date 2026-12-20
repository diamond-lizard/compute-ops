#!/usr/bin/env python3
# Check that a preview writes nothing and notices change, with make pytest.
"""A preview reads the guarded state, writes nothing and notices change."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import NOW
from destroy_records import instance
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from pathlib import Path

NO_START = ok('{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}')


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
