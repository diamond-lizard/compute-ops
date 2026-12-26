#!/usr/bin/env python3
# Follow an unclear create listed under an altered label to every question, make pytest.
"""The instance is shown with its ID at each question and is never matched."""

import io
from typing import TYPE_CHECKING

import pytest
from listed_wire_support import Altered, forget, rented
from rent_lifecycle_support import rows
from settle_attempt_support import Operator
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW

from compute_ops.core.rent_types import Status
from compute_ops.core.settlement_refusals import UnverifiedAbsenceError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

LINE = "vast:{} (label {}): current rate 0.42 USD/hour"
ALTERED: dict[str, Callable[[str], str]] = {
    "shortened": lambda label: label[:-1],
    "upper": str.upper,
    "extended": lambda label: f"{label}-1",
}
RECORDS = "SELECT * FROM resource"
ATTEMPTS = "SELECT status FROM attempt"


@pytest.mark.parametrize("how", ALTERED)
def test_the_retry_question_and_the_next_preview_show_it(
    tmp_path: Path, how: str
) -> None:
    wire, out = Altered(ALTERED[how]), io.StringIO()
    rig = Rig(tmp_path, wire=wire)
    result = rented(rig, "retry", out)
    line = LINE.format(NEW, wire.label())
    first_preview, after_cleanup = out.getvalue().split("cleanup found no vast", 1)
    retry_question, second_preview = after_cleanup.split("About to rent:")
    assert line not in first_preview
    assert line in retry_question
    assert line in second_preview
    assert result.status is Status.DECLINED
    assert len(wire.sent("PUT")) == 1
    assert rows(rig.access.root, RECORDS) == []
    assert rows(rig.access.root, ATTEMPTS) == [("released",)]


@pytest.mark.parametrize("how", ALTERED)
def test_the_release_question_and_the_next_preview_show_it(
    tmp_path: Path, how: str
) -> None:
    wire, out = Altered(ALTERED[how]), io.StringIO()
    rig = Rig(tmp_path, wire=wire)
    assert rented(rig, "later", io.StringIO()).status is Status.FOLLOW_UP
    line = LINE.format(NEW, wire.label())
    assert line in forget(rig, Operator())
    assert rows(rig.access.root, ATTEMPTS) == [("released",)]
    assert rented(rig, "later", out).status is Status.FOLLOW_UP
    assert line in out.getvalue().split("cleanup found no vast")[0]


@pytest.mark.parametrize(
    "label", [None, 7, [], {}, ""], ids=["null", "number", "list", "object", "empty"]
)
def test_without_a_label_nothing_is_released_or_rented_again(
    tmp_path: Path, label: object
) -> None:
    wire, out, operator = Altered(lambda _: label), io.StringIO(), Operator()
    rig = Rig(tmp_path, wire=wire)
    assert rented(rig, "retry", out).status is Status.FOLLOW_UP
    assert wire.label() == label
    assert "cleanup found no vast" not in out.getvalue()
    with pytest.raises(UnverifiedAbsenceError, match=f"vast:{NEW}"):
        forget(rig, operator)
    again = io.StringIO()
    assert rented(rig, "retry", again).status is Status.BLOCKED
    assert "About to rent" not in again.getvalue()
    assert (operator.asked, len(wire.sent("PUT"))) == (0, 1)
    assert rows(rig.access.root, RECORDS) == []
    assert rows(rig.access.root, ATTEMPTS) == [("unclear",)]
