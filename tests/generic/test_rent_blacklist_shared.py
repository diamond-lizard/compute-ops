#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_blacklist_shared.py
"""A rental failed by a shared volume offers no machine to blacklist."""

from typing import TYPE_CHECKING

import pytest
from auto_blacklist_support import entries
from fake_access import access_in
from rental_selection_support import offer

from compute_ops.core.rent_blacklist import noted
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.state.locks import writer
from compute_ops.core.volume_shared import VolumeSharedError, shared_failure
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("shared", [False, True], ids=["other", "shared-volume"])
def test_only_a_shared_volume_failure_offers_no_machine_to_avoid(
    tmp_path: Path, *, shared: bool
) -> None:
    access, _, _ = access_in(tmp_path)
    done = Delivery(Status.FAILED, "why", volume_shared=shared)
    with writer(access.root) as owner:
        done = noted(owner, access, offer(), done)
    assert done.blacklist_note.startswith("If you want") is not shared
    assert bool(done.blacklist_note) is not shared
    assert entries(access.root) == ()


def test_a_shared_volume_stays_the_failure_beneath_a_later_error() -> None:
    volume = ResourceId("vast", "55")
    later = OSError("the record could not be saved")
    later.__context__ = VolumeSharedError(volume, [ResourceId("vast", "5")])
    assert shared_failure(later)
    assert not shared_failure(OSError("disk full"))
    assert not shared_failure(None)
