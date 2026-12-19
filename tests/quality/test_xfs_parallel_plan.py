"""Exercise whole-module routing and fixture affinity for the XFS diagnostic."""

import pytest
from xfs_parallel_plan import Inventory, partition

_FIRST = "tests/generic/test_first.py::test_case"
_NEXT = "tests/generic/test_first.py::test_other"
_SECOND = "tests/generic/test_second.py::test_case"
_NEW = "tests/generic/test_new.py::test_case"
_LANES = (("first",), ("second",))


def test_new_modules_run_serially_and_reviewed_modules_stay_whole() -> None:
    inventory: Inventory = {_FIRST: [], _NEW: [], _NEXT: [], _SECOND: []}
    assert partition(inventory, _LANES) == ([_NEW], [_FIRST, _NEXT], [_SECOND])


def test_new_shared_fixture_consumer_keeps_both_affinity_groups_together() -> None:
    inventory = {
        _FIRST: ["installed_seed", "carried_seed"],
        _SECOND: ["carried_seed"],
        _NEW: ["installed_seed"],
        _NEXT: [],
    }
    assert partition(inventory, _LANES) == (list(inventory), [], [])


def test_duplicate_review_cannot_assign_a_module_to_both_workers() -> None:
    with pytest.raises(ValueError, match="Duplicate parallel module"):
        partition({_FIRST: []}, (("first",), ("first",)))
