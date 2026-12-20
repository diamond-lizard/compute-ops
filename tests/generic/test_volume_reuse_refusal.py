#!/usr/bin/env python3
# Check a rental never attaches a volume number this root cannot vouch for.
"""Reuse needs a recorded, free volume that is live on the offer's machine."""

import io
from typing import TYPE_CHECKING

import pytest
from fake_access import EchoTransport, access_in, nothing_recorded
from fake_agreement import holds
from fake_client import scripted_client
from fake_rental import offer_answer, request
from fake_transport import ok
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.rent import rent_named_offer
from compute_ops.providers.vast.volume_reuse_check import VolumeNotReusableError

if TYPE_CHECKING:
    from pathlib import Path

REUSE = VolumePlan(VolumeIntent.REUSE, existing_volume_id=9, existing_machine_id=20)


def recorded_work(root: Path) -> list[int]:
    """Count the operation and attempt rows the installation holds."""
    with viewed(root) as db:
        return [
            db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608
            for table in ("operation", "attempt")
        ]


def refused(parent: Path, kind: ResourceKind | None, machine: int = 20) -> list[str]:
    """Rent under a reuse of volume 9; return the methods sent, after a refusal."""
    access, bound, _ = access_in(parent)
    if kind is not None:
        adopted(bound, "9", kind)
    transport = EchoTransport([ok(offer_answer()), holds(9, machine)])
    with pytest.raises(VolumeNotReusableError, match="volume 9"):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(volume_plan=REUSE, mount_path="/volume"),
            Confirmation(given_in_advance=True, output=io.StringIO()),
        )
    assert not any(item.method == "PUT" for item in transport.requests)
    if kind is ResourceKind.VOLUME:
        assert recorded_work(bound.root) == [0, 0]
    if kind is None:
        assert nothing_recorded(bound.root)
    return [item.method for item in transport.requests]


def test_a_number_nothing_records_is_never_attached(tmp_path: Path) -> None:
    assert refused(tmp_path, None) == ["POST"]


def test_a_number_recorded_only_as_an_instance_is_never_attached(
    tmp_path: Path,
) -> None:
    assert refused(tmp_path, ResourceKind.INSTANCE) == ["POST"]


def test_a_recorded_volume_on_another_machine_is_never_attached(
    tmp_path: Path,
) -> None:
    assert refused(tmp_path, ResourceKind.VOLUME, machine=33) == ["POST", "GET"]
