#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rented_terms_reads.py
"""Every startup read counts, the first readable value settles, failure keeps it."""

from typing import TYPE_CHECKING

import pytest
from rented_terms_support import (
    DIFFERING,
    DISK,
    MATCHING,
    PRICE,
    UNDO,
    Reporting,
    warnings,
)
from vast_rental_adapter_support import Rig

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("reports", "hidden"),
    [
        (({}, DIFFERING, {}), 1),
        (({}, DIFFERING, {}), 0),
        (({}, {}, DIFFERING), 0),
    ],
    ids=["later-endpoint-read", "read-before-ssh", "readiness-poll"],
)
def test_a_value_first_shown_by_a_later_read_is_compared(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    reports: tuple[dict[str, object], ...],
    hidden: int,
) -> None:
    done = Rig(tmp_path, wire=Reporting(*reports, hidden=hidden)).rent().delivery
    assert done is not None
    assert done.status is Status.READY
    expected = [PRICE + UNDO, DISK + UNDO]
    assert done.terms_lines() == expected
    assert warnings(capsys.readouterr().err) == expected


@pytest.mark.parametrize(
    ("reports", "expected"),
    [
        ((MATCHING, DIFFERING), []),
        (({"dph_total": 0.5}, {"dph_total": 0.4, "disk_space": 64}), [PRICE]),
    ],
)
def test_the_first_readable_value_settles_each_field(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    reports: tuple[dict[str, object], ...],
    expected: list[str],
) -> None:
    done = Rig(tmp_path, wire=Reporting(*reports)).rent().delivery
    assert done is not None
    assert done.terms_lines() == [line + UNDO for line in expected]
    assert warnings(capsys.readouterr().err) == [line + UNDO for line in expected]


def test_a_difference_is_shown_before_ssh_has_answered(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig, during = Rig(tmp_path, wire=Reporting(DIFFERING)), []
    rig.ssh.during = lambda: during.append(capsys.readouterr().err)
    assert rig.rent().delivery is not None
    assert warnings(during[0]) == [PRICE + UNDO, DISK + UNDO]


@pytest.mark.parametrize("destroys", [True, False])
def test_a_failed_rental_offers_destroy_only_while_the_instance_may_remain(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], *, destroys: bool
) -> None:
    wire = Reporting(DIFFERING, hidden=10**9, destroys=destroys)
    result = Rig(tmp_path, wire=wire).rent()
    done = result.delivery
    assert done is not None
    assert done.status is Status.FAILED
    assert wire.sent("DELETE")
    undo = "" if destroys else UNDO
    assert done.terms_lines() == [PRICE + undo, DISK + undo]
    assert warnings(result.detail) == [PRICE + undo, DISK + undo]
    assert warnings(capsys.readouterr().err) == [PRICE + UNDO, DISK + UNDO]
