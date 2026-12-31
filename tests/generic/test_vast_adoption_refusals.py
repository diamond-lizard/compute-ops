#!/usr/bin/env python3
# Check a Vast adoption refuses what changed or cannot be proven, changing nothing.
"""Post-consent provider changes, volumes, identities: no mutation, no receipt."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named
from adoption_support import LABEL
from vast_adoption_support import (
    adopt_it,
    later_page,
    listing,
    row,
    scene,
    single,
    state_of,
    volumes,
)

from compute_ops.core.adopt import adopt
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.adoption import vast_adoption

if TYPE_CHECKING:
    from pathlib import Path

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
GONE = ['{"instances": null}']
SECOND = {
    "duplicate": ([single(), listing([row(), row(10)], 2)], "several resources"),
    "hidden": (
        [single(), listing([row(9, "other"), row(10, None)], 2)],
        "have none: vast:10;",
    ),
    "absent": ([single(), listing([row(10, "other")], 1)], "contradictory"),
    "gone": (GONE, "not on the account"),
}


@pytest.mark.parametrize("case", list(SECOND))
def test_a_change_after_consent_refuses_with_nothing_recorded(
    tmp_path: Path, case: str
) -> None:
    answers, match = SECOND[case]
    this, operator = scene(tmp_path, [*later_page(), *answers]), Operator()
    before = state_of(this)
    with pytest.raises(StateError, match=match):
        adopt_it(this, INSTANCE, "9", operator)
    assert operator.asked == 1
    assert {request.method for request in this.transport.requests} == {"GET"}
    assert state_of(this) == before


def test_a_vast_volume_label_carried_twice_refuses_adoption(
    tmp_path: Path,
) -> None:
    disk = {"id": 11, "name": LABEL, "status": "active"}
    both = volumes([disk, {**disk, "id": 12}])
    this, operator = scene(tmp_path, [both] * 2), Operator()
    before = state_of(this)
    with pytest.raises(StateError, match="Cannot rule out duplicates"):
        adopt_it(this, VOLUME, "11", operator)
    assert (operator.asked, len(this.transport.requests)) == (0, 2)
    assert state_of(this) == before


@pytest.mark.parametrize(
    ("provider", "native", "match"),
    [
        ("other", "9", "not on the verified account's provider"),
        ("vast", "09", "not a valid Vast identifier"),
    ],
)
def test_a_foreign_or_malformed_identity_is_refused_before_any_read(
    tmp_path: Path, provider: str, native: str, match: str
) -> None:
    this, operator = scene(tmp_path, []), Operator()
    request = named(INSTANCE, native, provider)
    before = state_of(this)
    with pytest.raises(StateError, match=match):
        adopt(vast_adoption(this.access, operator.confirmation()), request)
    assert (operator.asked, this.transport.requests) == (0, [])
    assert state_of(this) == before
