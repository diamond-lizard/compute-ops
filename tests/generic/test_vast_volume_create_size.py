#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_volume_create_size.py
"""A new volume listed with no usable size is warned about, rented with and kept."""

from typing import TYPE_CHECKING

import pytest
from vast_rental_wire_support import NEW
from vast_volume_create_support import FRESH, attempts, rig_of, sent
from vast_volume_create_wire import MADE, VOLUMES

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("size", [None, 128.5], ids=["missing", "not whole"])
def test_no_usable_listed_size_is_warned_about_and_the_volume_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], size: float | None
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.changes = {"disk_space": size}
    result = rig.rent(FRESH)
    assert result.status is Status.RENTED
    done = result.delivery
    assert done is not None
    assert done.status is Delivered.READY
    warning = (
        f"Warning: Vast lists no usable size for the new volume vast:{MADE}; "
        "128 GiB was bought; the rental continues"
    )
    assert capsys.readouterr().err.count(warning) == 1
    assert sent(wire) == [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]
    assert attempts(rig) == [
        ("volume", "confirmed", str(MADE)),
        ("instance", "confirmed", str(NEW)),
    ]
