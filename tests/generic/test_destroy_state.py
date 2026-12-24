#!/usr/bin/env python3
# Check what a destruction leaves behind in the state, with make pytest.
"""Only the exact target is settled, the result survives a reopen, no legacy files."""

from typing import TYPE_CHECKING

from destroy_answers import DELETED, EMPTY, LISTED, LIVE
from destroy_ledger import deletions, recorded, try_outcomes, try_replies
from destroy_records import instance
from destroy_support import destroy_instance, destroy_volume, site
from fake_transport import ScriptedTransport
from operation_support import busy
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.snapshots import local_evidence, observe
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

LEGACY = {"instances.json", "volumes.json", "attempts.json", "host-keys.json"}


def test_a_fresh_writer_sees_the_settled_state_and_no_held_lock(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    root = place.bound.root
    with writer(root) as owner:
        stamp = local_evidence(owner.root).observed
        with viewed(root) as db:
            assert recorded_all(db) == ()
    assert stamp.revision > place.bound.first.revision
    assert deletions(place) == (("instance", "9", "deleted"),)
    assert try_outcomes(place) == ("uncertain",)
    assert try_replies(place) == ("deleted",)
    for item in observe(root).operations:
        assert item.liveness is not Liveness.ACTIVE
        assert not busy(root, item.work.outcome.op_id)


def test_only_the_exact_kind_and_number_is_settled(installed_site: Site) -> None:
    place = installed_site
    adopted(place.bound, "9", ResourceKind.VOLUME)
    instance(place)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    assert recorded(place) == (("volume", "9"),)


def test_deleting_a_volume_leaves_an_instance_with_the_same_number(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "11", ResourceKind.INSTANCE)
    adopted(place.bound, "11", ResourceKind.VOLUME)
    destroy_volume(place, ScriptedTransport([LISTED, DELETED]))
    assert recorded(place) == (("instance", "11"),)
    assert deletions(place) == (("volume", "11", "deleted"),)


def test_no_legacy_file_is_emitted_by_destroying_or_reopening(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    root = place.bound.root
    for _ in range(2):
        assert not list(root.rglob("*.json"))
        assert not {path.name for path in root.rglob("*")} & LEGACY
        with writer(root):
            local_evidence(root)
