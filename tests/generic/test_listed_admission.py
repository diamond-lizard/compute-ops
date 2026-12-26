#!/usr/bin/env python3
# Check which unrecorded instances stop a Vast admission, with make pytest.
"""Only one which was not shown stops it; advance consent rents beside one."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from vast_rental_adapter_support import Rig

from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

FOREIGN: dict[str, object] = {"id": 5, "label": "mine", "actual_status": "running"}


def listed_at(record: dict[str, object] | None, rig: Rig) -> None:
    """Change what the account lists."""
    rig.wire.record = record


@pytest.mark.parametrize(
    ("before", "during", "status", "creates"),
    [
        (FOREIGN, FOREIGN, Status.RENTED, 1),
        (None, FOREIGN, Status.STALE, 0),
        (FOREIGN, None, Status.RENTED, 1),
    ],
    ids=["shown", "appeared", "vanished"],
)
def test_only_an_unshown_instance_stops_admission(
    tmp_path: Path,
    before: dict[str, object] | None,
    during: dict[str, object] | None,
    status: Status,
    creates: int,
) -> None:
    rig = Rig(tmp_path)
    listed_at(before, rig)
    result = rig.rent(change=partial(listed_at, during))
    assert result.status is status
    assert len(rig.wire.sent("PUT")) == creates


def test_advance_consent_rents_beside_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Rig(tmp_path)
    listed_at(FOREIGN, rig)
    assert rig.rent().status is Status.RENTED
    assert "vast:5 (label mine): current rate unknown" in capsys.readouterr().err
    assert len(rig.wire.sent("PUT")) == 1


ODD_LABELS = pytest.mark.parametrize(
    "label", [7, [], {}, "", None], ids=["number", "list", "object", "empty", "null"]
)
NO_LABEL = "vast:5 (no label): current rate unknown"


@ODD_LABELS
def test_one_without_a_usable_label_is_shown_and_rents_beside_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], label: object
) -> None:
    rig = Rig(tmp_path)
    listed_at(FOREIGN | {"label": label}, rig)
    assert rig.rent().status is Status.RENTED
    assert NO_LABEL in capsys.readouterr().err
    assert len(rig.wire.sent("PUT")) == 1


@ODD_LABELS
def test_one_without_a_usable_label_appearing_after_consent_stops(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], label: object
) -> None:
    rig, asked = Rig(tmp_path), list[Rig]()

    def consented(seen: Rig) -> None:
        asked.append(seen)
        listed_at(FOREIGN | {"label": label}, seen)

    result = rig.rent(change=consented)
    assert result.status is Status.STALE
    assert "now also shows vast:5 without a local record" in result.detail
    assert "vast:5" not in capsys.readouterr().err
    assert len(asked) == 1
    assert rig.wire.sent("PUT") == []
