#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rented_terms.py
"""A new instance's price and disk are compared with what was accepted."""

from typing import TYPE_CHECKING

import pytest
from rented_terms_support import (
    DIFFERING,
    DISK,
    MATCHING,
    NAMED,
    NO_DISK,
    NO_PRICE,
    PRICE,
    UNDO,
    Reporting,
    routes,
    warnings,
)
from state_fixtures import viewed
from vast_rental_adapter_support import Rig

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.term_reads import read_terms
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_delivery_types import Delivery


def rented(rig: Rig) -> Delivery:
    done = rig.rent().delivery
    assert done is not None
    assert done.status is Status.READY
    assert rig.wire.sent("DELETE") == []
    return done


@pytest.mark.parametrize(
    ("reported", "expected"),
    [
        (MATCHING, []),
        ({**MATCHING, "dph_total": 0.5}, [PRICE]),
        ({**MATCHING, "disk_space": 32.0}, [DISK]),
        (DIFFERING, [PRICE, DISK]),
    ],
)
def test_a_difference_is_warned_once_and_repeated_at_the_end(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    reported: dict[str, object],
    expected: list[str],
) -> None:
    rig = Rig(tmp_path, wire=Reporting(reported))
    done = rented(rig)
    said = capsys.readouterr().err
    assert warnings(said) == [line + UNDO for line in expected]
    assert done.terms_lines() == [line + UNDO for line in expected]
    assert "not compared" not in said
    assert done.instance is not None
    assert done.instance.attempt_id is not None
    with viewed(rig.access.root) as db:
        kept = read_terms(db, done.instance.attempt_id, ResourceKind.INSTANCE)
    assert isinstance(kept, InstanceTerms)
    assert (str(kept.hourly_rate), kept.disk_gb) == ("0.4", 64)


def test_values_never_reported_are_said_not_to_be_compared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    done = rented(Rig(tmp_path, wire=Reporting()))
    assert done.terms_lines() == [NO_PRICE, NO_DISK]
    assert NAMED not in capsys.readouterr().err


def test_comparing_adds_no_provider_request(tmp_path: Path) -> None:
    sent = []
    for name, reported in (("none", {}), ("same", MATCHING), ("other", DIFFERING)):
        wire = Reporting(reported)
        rented(Rig(tmp_path / name, wire=wire))
        assert wire.reads == 3
        sent.append(routes(wire))
    assert sent[0] == sent[1] == sent[2]
