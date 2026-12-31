#!/usr/bin/env python3
# Check the Vast port reads exactly: IDs, labels, hidden names and volumes.
"""A label is unique only if one listed target has it; no rate is ever invented."""

import json
from typing import TYPE_CHECKING

import pytest
from adoption_support import LABEL
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_adoption_support import listing, row, single, volumes

from compute_ops.core.adoption_types import Exposure
from compute_ops.core.state.resources import Target
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.vast.adoption_port import VastAdoptionPort

if TYPE_CHECKING:
    from collections.abc import Sequence

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
DISK = {"id": 11, "name": LABEL, "status": "active"}


def port(*answers: str) -> tuple[VastAdoptionPort, ScriptedTransport]:
    """Build the port over a client answering from the script."""
    transport = ScriptedTransport([ok(text) for text in answers])
    return VastAdoptionPort(scripted_client(transport)), transport


def test_an_exact_instance_id_and_its_unique_label_are_targets() -> None:
    this, _ = port(single(), listing([row()], 1))
    target = Target(ResourceId("vast", "9"), INSTANCE, LABEL)
    assert this.find(INSTANCE, "9") == ExactMatch(target)
    assert this.find_label(INSTANCE, LABEL) == ExactMatch(target)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (single(label=None), Inconclusive.LABELS_UNAVAILABLE),
        (single(label=""), Inconclusive.LABELS_UNAVAILABLE),
        (json.dumps({"instances": None}), CompleteNegative()),
        ("{}", Inconclusive.INCOMPLETE_INVENTORY),
    ],
)
def test_a_hidden_or_missing_or_malformed_instance_is_never_a_target(
    answer: str, expected: object
) -> None:
    assert port(answer)[0].find(INSTANCE, "9") == expected


@pytest.mark.parametrize("native", ["09", "x", "-1", "0", ""])
def test_a_malformed_identity_is_refused_before_any_read(native: str) -> None:
    this, transport = port()
    with pytest.raises(StateError, match="not a valid Vast identifier"):
        this.find(INSTANCE, native)
    assert transport.requests == []


@pytest.mark.parametrize(
    ("rows", "unique"),
    [([DISK], True), ([DISK, {**DISK, "id": 12}], False)],
)
def test_a_volume_label_is_unique_only_if_one_listed_volume_has_it(
    rows: Sequence[dict[str, object]], *, unique: bool
) -> None:
    this, _ = port(volumes([DISK]), volumes(list(rows)))
    match = ExactMatch(Target(ResourceId("vast", "11"), VOLUME, LABEL))
    assert this.find(VOLUME, "11") == match
    expected = match if unique else Inconclusive.AMBIGUOUS_MATCH
    assert this.find_label(VOLUME, LABEL) == expected


def test_no_live_rate_is_claimed_and_no_read_is_made_for_one() -> None:
    this, transport = port()
    assert this.exposure(INSTANCE, "9") == Exposure()
    assert this.exposure(VOLUME, "11") == Exposure()
    assert (this.provider, transport.requests) == ("vast", [])


@pytest.mark.parametrize(
    ("space", "expected"), [(128, 128), (128.5, None), (0, None), (None, None)]
)
def test_a_volumes_listed_size_comes_from_the_read_already_made(
    space: float | None, expected: int | None
) -> None:
    this, transport = port(volumes([{**DISK, "disk_space": space}]))
    target = Target(ResourceId("vast", "11"), VOLUME, LABEL)
    assert this.find(VOLUME, "11") == ExactMatch(target)
    assert this.exposure(VOLUME, "11") == Exposure(size_gb=expected)
    assert len(transport.requests) == 1
