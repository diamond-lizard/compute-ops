"""Derive the XFS subset without matching similar names or accepting stale input."""

import pytest
from xfs_contract_manifest import EXACT_CASES, MODULES
from xfs_hybrid_manifest import selectors
from xfs_hybrid_selection import derive, validate_inventory

_A = "tests/generic/test_a.py"
_NODES = [
    f"{_A}::test_one[x]",
    f"{_A}::test_one[y]",
    f"{_A}::test_one_more[x]",
    f"{_A}::test_two",
    "tests/generic/test_ab.py::test_one[x]",
]


@pytest.mark.parametrize(
    ("selector", "wanted"),
    [
        (_A, _NODES[:4]),
        (f"{_A}::test_one", _NODES[:2]),
        (f"{_A}::test_one[y]", [_NODES[1]]),
        (f"{_A}::test_two", [_NODES[3]]),
        ("tests/generic/test_ab.py", [_NODES[4]]),
    ],
)
def test_a_selector_matches_only_its_module_function_or_variant(
    selector: str, wanted: list[str]
) -> None:
    assert derive(_NODES, [selector]) == wanted


def test_overlapping_selectors_keep_inventory_order_without_duplicates() -> None:
    chosen = derive(_NODES, [f"{_A}::test_one", _A])
    assert chosen == _NODES[:4]


def test_a_stale_selector_fails_even_when_others_match() -> None:
    with pytest.raises(ValueError, match=r"test_two\[gone\]"):
        derive(_NODES, [_A, f"{_A}::test_two[gone]"])


@pytest.mark.parametrize(
    "nodes",
    [[], [_NODES[0], _NODES[0]], ["test_a.py::test_one"]],
)
def test_an_empty_duplicate_or_unrooted_inventory_is_refused(
    nodes: list[str],
) -> None:
    with pytest.raises(ValueError, match=r"empty|duplicate|rooted"):
        validate_inventory(nodes)


def test_the_baseline_is_kept_and_whole_modules_replace_covered_cases() -> None:
    chosen = selectors()
    modules = {s for s in chosen if "::" not in s}
    exact = {s for s in chosen if "::" in s}
    assert len(set(chosen)) == len(chosen)
    assert modules.issuperset(MODULES)
    assert not {s for s in exact if s.partition("::")[0] in modules}
    for case in EXACT_CASES:
        assert case in exact or case.partition("::")[0] in modules
