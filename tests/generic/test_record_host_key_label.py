#!/usr/bin/env python3
# Check recording warns of a changed label and refuses one that changes mid-question.
"""The recorded label stays; what the provider lists is shown and held to."""

import json
from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from fake_transport import ok
from host_key_fakes import FREE, OWNED
from record_host_key_fixtures import bare
from record_host_key_support import record, refuses
from state_fixtures import viewed

from compute_ops.core.host_key_record_types import Recorded
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from host_key_scene import Scene

SAVED = object()
UNLISTED = object()


def saved_label(this: Scene) -> str:
    """Read the label the installation holds for the instance."""
    with viewed(this.root) as db:
        found = recorded(db, this.held.identity, ResourceKind.INSTANCE)
    assert found is not None
    return found.target.label


def listing(this: Scene, *labels: object) -> None:
    """Script one instance answer per label: the saved one, a value, or no field."""
    answers = []
    for label in labels:
        row: dict[str, object] = {"id": 9, "ssh_host": "proxy", "ssh_port": 100}
        if label is not UNLISTED:
            row["label"] = saved_label(this) if label is SAVED else label
        answers.append(ok(json.dumps({"instances": row})))
    this.transport.answers[:] = answers


def test_the_recorded_label_brings_no_warning(tmp_path: Path) -> None:
    this, operator = bare(tmp_path), Operator()
    listing(this, SAVED, SAVED)
    assert record(this, operator).kind is Recorded.FIRST
    assert "Warning" not in operator.shown.getvalue()


@pytest.mark.parametrize("adopt", [False, True])
@pytest.mark.parametrize(
    ("label", "now"),
    [
        ("other", "label other"),
        (UNLISTED, "no label"),
        ("", "no label"),
        (5, "no label"),
        ("a\nWarning: b\u202e", "label a\\nWarning: b\\u202e"),
    ],
)
def test_another_listed_label_is_warned_of_and_the_saved_one_kept(
    tmp_path: Path, label: object, now: str, *, adopt: bool
) -> None:
    this, operator = bare(tmp_path, adopt=adopt), Operator()
    saved = saved_label(this)
    listing(this, label, label)
    assert record(this, operator).kind is Recorded.FIRST
    warning = (
        f"Warning: vast:9 was recorded with label {saved}, but is now listed "
        f"with {now}."
    )
    lines = operator.shown.getvalue().splitlines()
    assert [line for line in lines if line.startswith("Warning:")] == [warning]
    assert (operator.asked, saved_label(this)) == (1, saved)


@pytest.mark.parametrize(
    ("shown", "later"),
    [
        (SAVED, "other"),
        ("other", SAVED),
        ("other", "third"),
        (SAVED, UNLISTED),
    ],
)
def test_a_label_changed_after_the_question_records_nothing(
    tmp_path: Path, shown: object, later: object
) -> None:
    this, operator = bare(tmp_path), Operator()
    listing(this, shown, later)
    refuses(this, "provider label changed since you answered", operator)
    assert operator.asked == 1
    assert this.transport.probes == [FREE, OWNED]
    assert this.observer.calls == [("proxy", 100)]
