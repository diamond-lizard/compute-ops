#!/usr/bin/env python3
# Check that each past is recognised by instance ID and by exact label.
"""Every past comes from production writes on real state; only listings are given."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from destroy_support import site
from returned_adoption_support import (
    deleted,
    forgotten,
    forgotten_unseen,
    manual_gone,
    release,
    rental_gone,
)
from returned_scene_support import found

from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.returned_history import Past

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

type Leave = Callable[[Site], str]

ATTEMPTED: list[tuple[Leave, Past]] = [
    (rental_gone, Past.GONE),
    (deleted, Past.DELETED),
    (forgotten, Past.REMOVED),
    (forgotten_unseen, Past.FORGOTTEN),
    (release, Past.RELEASED),
]
RECORDED: list[tuple[Leave, Past]] = [*ATTEMPTED[:4], (manual_gone, Past.GONE)]


@pytest.mark.parametrize(("leave", "past"), RECORDED)
def test_a_past_id_is_recognised_under_a_changed_label(
    tmp_path: Path, leave: Leave, past: Past
) -> None:
    place = site(tmp_path)
    leave(place)
    (item,) = found(place, ("9", "renamed"))
    assert (item.instance.native_id, item.past, item.label) == ("9", past, "renamed")
    assert (item.accepted is None) == (item.attempt_id is None)


@pytest.mark.parametrize(("leave", "past"), ATTEMPTED)
def test_a_past_label_is_recognised_under_another_id(
    tmp_path: Path, leave: Leave, past: Past
) -> None:
    place = site(tmp_path)
    label = leave(place)
    (item,) = found(place, ("55", label))
    assert (item.instance.native_id, item.past, item.archived) == ("55", past, False)
    assert str(item.attempt_id).endswith(label.rpartition("_")[2])
    assert isinstance(item.accepted, Rate)
    assert item.accepted.amount == Decimal("0.012345678901234567890123456789")
    assert (item.accepted.currency, item.accepted.unit) == ("USD", "hour")
