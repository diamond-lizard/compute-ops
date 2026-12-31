#!/usr/bin/env python3
# Check what a later rent reports for unfinished rentals, with make pytest.
"""Unresolved, surviving and retained resources, reported and never acted on."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH
from create_attempt_support import Lookup
from rental_fixtures import running
from rental_later_recovery_support import interrupted, recover, rows
from state_fixtures import bind

from compute_ops.core.destroy_resume_results import BILLING
from compute_ops.core.instance_names import qualified
from compute_ops.core.rental_resource_report import Holding
from compute_ops.core.state.rental import Attachment, MountLevel
from compute_ops.providers.base import provider_observation as obs
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

TABLES = ("attempt", "resource", "rental", "operation", "deletion")
MOUNT = Attachment("/data", MountLevel.EXACT, 120, ResourceId("vast", "9"))
EXISTING = replace(FRESH, attachment=MOUNT)


def state(bound: Bound) -> list[list[tuple[object, ...]]]:
    return [rows(bound, f"SELECT * FROM {name}") for name in TABLES]  # noqa: S608


def label(bound: Bound, kind: ResourceKind) -> str:
    sql = f"SELECT label FROM attempt WHERE kind = '{kind.value}'"  # noqa: S608
    return str(rows(bound, sql)[0][0])


def test_unidentified_fresh_volume_is_reported_by_label_with_its_charges(
    tmp_path: Path,
) -> None:
    bound = interrupted(tmp_path, "volume")
    before = state(bound)
    found, port = recover(bound, Lookup([obs.CompleteNegative()]))
    (item,) = found.handled
    (volume,) = item.resources
    wanted = (ResourceKind.VOLUME, Holding.UNRESOLVED, None, "lookup")
    assert (volume.kind, volume.holding, volume.identity, volume.stage) == wanted
    assert volume.label == label(bound, ResourceKind.VOLUME)
    assert volume.label in volume.detail
    assert BILLING in volume.detail
    assert item.cleanup is None
    assert (port.looked, state(bound)) == ([], before)


def test_known_linked_volume_survives_a_later_negative_instance_lookup(
    tmp_path: Path,
) -> None:
    bound = interrupted(tmp_path, "instance")
    before = state(bound)
    found, port = recover(bound, Lookup([obs.CompleteNegative()]))
    (item,) = found.handled
    instance, volume = item.resources
    assert instance.kind is ResourceKind.INSTANCE
    assert instance.holding is Holding.UNRESOLVED
    assert instance.label == label(bound, ResourceKind.INSTANCE)
    assert instance.identity is None
    assert BILLING in instance.detail
    assert (volume.kind, volume.holding) == (ResourceKind.VOLUME, Holding.SURVIVING)
    assert volume.identity == ResourceId("vast", "0011")
    assert volume.stage == "cleanup_volume"
    assert "vast:0011" in volume.detail
    assert BILLING in volume.detail
    assert item.cleanup is None
    assert (port.looked, state(bound)) == ([], before)


def test_preexisting_volume_is_retained_and_never_a_deletion_target(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    with running(bound, EXISTING) as ex:
        ex.unclear()
    before = state(bound)
    found, port = recover(bound, Lookup([obs.CompleteNegative()]))
    (item,) = found.handled
    instance, volume = item.resources
    assert (instance.holding, instance.identity) == (Holding.UNRESOLVED, None)
    assert (volume.kind, volume.holding) == (ResourceKind.VOLUME, Holding.RETAINED)
    assert volume.identity == ResourceId("vast", "9")
    assert qualified(volume.identity) == "vast:9"
    assert (volume.label, volume.stage) == (None, None)
    assert "volume vast:9" in volume.detail
    assert "retained" in volume.detail
    assert [r.holding for r in item.resources].count(Holding.SURVIVING) == 0
    assert (port.looked, state(bound)) == ([], before)
    assert rows(bound, "SELECT * FROM deletion") == []
