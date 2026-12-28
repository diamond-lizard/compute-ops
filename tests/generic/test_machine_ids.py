#!/usr/bin/env python3
# Check how machine numbers are read, merged, counted and limited.
"""Nothing here touches state, and no range is ever expanded."""

import re

import pytest

from compute_ops.maintenance import MachineIds

TOP = 2**63 - 1


def test_a_list_with_a_range_counts_each_machine() -> None:
    ids = MachineIds.parse("123,456-789,10,2")
    assert ids.count == 337
    assert ids.ranges == ((2, 2), (10, 10), (123, 123), (456, 789))
    probed = (1, 2, 455, 456, 789, 790)
    assert [number for number in probed if number in ids] == [2, 456, 789]


@pytest.mark.parametrize(
    ("text", "ranges"),
    [
        ("5,3-6,4,5", ((3, 6),)),
        ("4-6,1-3", ((1, 6),)),
        ("7-7", ((7, 7),)),
        (str(TOP), ((TOP, TOP),)),
        (f"1-{TOP}", ((1, TOP),)),
    ],
)
def test_overlapping_and_touching_parts_are_merged(
    text: str, ranges: tuple[tuple[int, int], ...]
) -> None:
    ids = MachineIds.parse(text)
    assert ids.ranges == ranges
    assert ids.count == sum(high - low + 1 for low, high in ranges)
    assert MachineIds.parse(str(ids)) == ids


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("", "Part 1 of the machine numbers is empty"),
        ("1,,2", "Part 2 of the machine numbers is empty"),
        (",1", "Part 1 of the machine numbers is empty"),
        ("1,", "Part 2 of the machine numbers is empty"),
        ("2,9-7", "The range '9-7' ends below its start"),
        ("2,0", "'0' is not"),
        ("0-4", "'0-4' is not"),
        ("-5", "'-5' is not"),
        ("5-", "'5-' is not"),
        ("1-2-3", "'1-2-3' is not"),
        ("+7", "'+7' is not"),
        ("1, 2", "' 2' is not"),
        ("1 - 2", "'1 - 2' is not"),
        ("1.5", "'1.5' is not"),
        ("1_0", "'1_0' is not"),
        ("\u0667", "'\u0667' is not"),
        ("1,a\x1b", r"'a\x1b' is not"),
        (str(TOP + 1), f"'{TOP + 1}' is not"),
        (f"1-{TOP + 1}", f"'1-{TOP + 1}' is not"),
        pytest.param("9" * 5000, f"'{'9' * 40}...' is not", id="5000-digits"),
    ],
)
def test_a_faulty_part_is_refused_and_named(text: str, said: str) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(said)}"):
        MachineIds.parse(text)


def test_numbers_given_directly_are_checked_and_merged() -> None:
    assert MachineIds.of(3, 1, 2, 3) == MachineIds.parse("1-3")
    with pytest.raises(ValueError, match="At least one"):
        MachineIds.of()
    with pytest.raises(ValueError, match="at least 1"):
        MachineIds.of(0)
    with pytest.raises(TypeError):
        MachineIds(((True, True),))
    with pytest.raises(ValueError, match="at least 9"):
        MachineIds(((9, 7),))


@pytest.mark.parametrize("text", ["1-1000", "1-600,500-1000", "1-999,5000"])
def test_a_thousand_distinct_machines_can_be_added(text: str) -> None:
    ids = MachineIds.parse(text)
    ids.require_addable()
    assert ids.count == 1000


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("456-7890", "456-7890 covers 7,435 machines; at most 1,000 "),
        ("1-1000,2000", "1-1000,2000 covers 1,001 machines; at most 1,000 "),
    ],
)
def test_more_cannot_be_added(text: str, said: str) -> None:
    with pytest.raises(ValueError, match=said):
        MachineIds.parse(text).require_addable()
