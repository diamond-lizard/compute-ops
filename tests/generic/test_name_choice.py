#!/usr/bin/env python3
# Check with make pytest that no create takes a name which something carries.
"""Real local records; only the provider listing, pause and IDs are scripted."""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from attempt_support import INSTANCE, POLICY
from create_attempt_support import LOST
from fake_access import access_in
from name_scripts import Listed, ending, shown
from name_support import begin_rental

from compute_ops.core.labels import tool_label
from compute_ops.core.name_choice import NameRefusedError, choose_name
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.reports.inventory_types import InventoryBatch
    from compute_ops.providers.base.provider_inventory import InstanceInfo

TAKEN = "0000beef"
NAME = f"compute_ops_{TAKEN}"
KIND = ResourceKind.INSTANCE


def test_a_name_in_local_records_is_passed_over(tmp_path: Path) -> None:
    access, bound, _ = access_in(tmp_path)
    args = (access, bound.account, POLICY, INSTANCE, lambda: None)
    with begin_rental(*args) as (run, _):
        used = run.attempt.label
    fresh = uuid4()
    script = Listed([shown()], [ending(used[-8:]), fresh])
    found = choose_name(access.root, script.source(), "vast", KIND, "compute_ops")
    assert found.label == tool_label("compute_ops", fresh.hex)
    assert (script.slept, script.reads) == ([5.0], 1)


def test_a_listed_name_is_passed_over_against_a_fresh_listing(tmp_path: Path) -> None:
    access, _, _ = access_in(tmp_path)
    fresh = uuid4()
    script = Listed([shown(NAME), shown(NAME)], [ending(TAKEN), fresh])
    found = choose_name(access.root, script.source(), "vast", KIND, "compute_ops")
    assert found.attempt_id == fresh.hex
    assert (script.slept, script.reads) == ([5.0], 2)


def test_a_similar_listed_name_does_not_take_a_name(tmp_path: Path) -> None:
    access, _, _ = access_in(tmp_path)
    script = Listed([shown(f"{NAME}0", f"x{NAME}", NAME.upper())], [ending(TAKEN)])
    found = choose_name(access.root, script.source(), "vast", KIND, "compute_ops")
    assert (found.label, script.slept) == (NAME, [])


def test_three_taken_names_create_nothing(tmp_path: Path) -> None:
    access, _, _ = access_in(tmp_path)
    script = Listed([shown(NAME)], [ending(TAKEN) for _ in range(3)])
    with pytest.raises(NameRefusedError, match="all in use"):
        choose_name(access.root, script.source(), "vast", KIND, "compute_ops")
    assert (script.slept, script.reads) == ([5.0, 5.0], 3)


@pytest.mark.parametrize(
    "answer", [LOST, shown(complete=False)], ids=["failed", "partial"]
)
def test_an_unreadable_listing_records_no_rental(
    tmp_path: Path, answer: InventoryBatch[InstanceInfo] | BaseException
) -> None:
    access, _, _ = access_in(tmp_path)
    script = Listed([answer])
    with pytest.raises(NameRefusedError, match="could not be read completely"):
        choose_name(access.root, script.source(), "vast", KIND, "compute_ops")
    assert script.slept == []
