#!/usr/bin/env python3
# Check releasing an unresolved volume creation on a person's answer, make pytest.
"""A full listing is shown, never taken as proof; only reads reach the provider."""

from typing import TYPE_CHECKING

from resource_fixtures import adopted
from settle_attempt_support import Operator
from state_fixtures import viewed
from volume_release_support import listing, row, trial

from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import RESTRICTED_KEY_WARNING

if TYPE_CHECKING:
    from pathlib import Path

    from volume_release_support import Trial

NAMED = row(5, name="mine")
TWICE = row(6, name="b", label="a")
BARE = row(7)
ODD = row(8, volume_name="two\nlines")
TWO_READS = [("GET", "volumes"), ("GET", "volumes")]


def released(found: Trial) -> None:
    """Require a durable release reached by two reads and two account proofs."""
    assert found.sent() == TWO_READS
    assert (found.operator.asked, found.verified) == (1, 2)
    assert found.status() is AttemptStatus.RELEASED
    with viewed(found.bound.root) as db:
        assert unresolved(db) == ()


def test_an_empty_listing_is_released_only_on_the_answer(tmp_path: Path) -> None:
    found = trial(tmp_path)
    reads_when_asked: list[int] = []
    found.operator = Operator(
        during=lambda: reads_when_asked.append(len(found.wire.requests))
    )
    said = found.release(listing(), listing())
    attempt = found.attempt
    assert said.startswith(
        f"Release unclear volume creation attempt {attempt.attempt_id} "
        f"(label {attempt.label}).\n"
        "No listed volume is without a local record.\n"
        "Check your volumes in the Vast console before agreeing. The volume may "
        "still exist, or appear later, and bill. Nothing is destroyed.\n"
        f"{RESTRICTED_KEY_WARNING}"
    )
    assert reads_when_asked == [1]
    released(found)


def test_every_unrecorded_volume_is_shown_with_all_its_names(tmp_path: Path) -> None:
    found = trial(tmp_path)
    rows = (NAMED, TWICE, BARE, ODD)
    said = found.release(listing(*rows), listing(*rows))
    assert (
        "Listed volumes without a local record:\n"
        "  vast:5 (name mine)\n"
        "  vast:6 (names a, b)\n"
        "  vast:7 (no name)\n"
        "  vast:8 (name two\\nlines)\n"
        "One of them may be this request's volume, because the name that was sent "
        "may not be returned; others may be your own.\n"
    ) in said
    released(found)


def test_a_vanished_a_similar_and_a_recorded_volume_do_not_refuse(
    tmp_path: Path,
) -> None:
    found = trial(tmp_path)
    adopted(found.bound, "9", ResourceKind.VOLUME)
    label = found.attempt.label
    similar = (
        row(1, name=f"{label}0"),
        row(2, label=label[:-1]),
        row(3, volume_name=label.upper()),
    )
    recorded = row(9, name="kept")
    said = found.release(listing(*similar, NAMED, recorded), listing(*similar))
    assert "vast:9" not in said
    assert "vast:5 (name mine)" in said
    released(found)


def test_an_unlisted_candidate_is_named_and_released(tmp_path: Path) -> None:
    found = trial(tmp_path, candidate="77")
    said = found.release(listing(NAMED), listing(NAMED))
    assert "Its saved unproven ID, volume vast:77, is not listed.\n" in said
    released(found)
