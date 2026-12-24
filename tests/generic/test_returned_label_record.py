#!/usr/bin/env python3
# Check a gone record's exact label marks another listed instance, manual ones too.
"""The record is adopted and marked gone by production writes."""

from typing import TYPE_CHECKING

from destroy_support import site
from returned_scene_support import found, gone_record

from compute_ops.core.state.returned_history import Past

if TYPE_CHECKING:
    from pathlib import Path


def test_a_gone_manual_records_label_returns_under_another_id(tmp_path: Path) -> None:
    place = site(tmp_path)
    label = gone_record(place)
    (item,) = found(place, ("55", label))
    assert (item.instance.native_id, item.past, item.past_id) == ("55", Past.GONE, "9")
    assert found(place, ("55", "other")) == ()
