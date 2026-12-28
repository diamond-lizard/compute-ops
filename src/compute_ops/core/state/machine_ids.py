#!/usr/bin/env python3
# Import the value which names several machine numbers of one provider.
"""Numbers are kept as ranges, so a large range costs no more than one number.

``MachineIds.parse`` reads the text form, such as ``123,456-789,10,2``.
"""

from bisect import bisect_right
from dataclasses import dataclass
from operator import itemgetter
from typing import TYPE_CHECKING, Final, Self

from compute_ops.core.state.machine_id_text import parsed_ranges, shortened
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

MAX_ADDED: Final = 1_000

type _Range = tuple[int, int]


def _merged(ranges: Iterable[_Range]) -> tuple[_Range, ...]:
    """Sort the ranges and join those which overlap or touch."""
    merged: list[_Range] = []
    for low, high in sorted(ranges):
        if merged and low <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], high))
        else:
            merged.append((low, high))
    return tuple(merged)


@dataclass(frozen=True, slots=True)
class MachineIds:
    """One or more machine numbers, as inclusive ranges.

    ``ranges`` may be given in any order and may overlap; they are stored sorted,
    disjoint and joined. ``str`` gives the text form.
    """

    ranges: tuple[_Range, ...]

    def __post_init__(self) -> None:
        """Require positive numbers SQLite can hold, and at least one."""
        given = tuple(self.ranges)
        for low, high in given:
            checked_integer(low, minimum=1)
            checked_integer(high, minimum=low)
        if not given:
            message = "At least one machine number is needed"
            raise ValueError(message)
        object.__setattr__(self, "ranges", _merged(given))

    @classmethod
    def of(cls, *numbers: int) -> Self:
        """Return the value holding these numbers."""
        return cls(tuple((number, number) for number in numbers))

    @classmethod
    def parse(cls, text: str) -> Self:
        """Read numbers and ranges separated by commas; else raise ``ValueError``."""
        return cls(parsed_ranges(text))

    @property
    def count(self) -> int:
        """Say how many distinct numbers there are."""
        return sum(high - low + 1 for low, high in self.ranges)

    def __contains__(self, number: int) -> bool:
        """Say whether the number is one of these."""
        at = bisect_right(self.ranges, number, key=itemgetter(0))
        return at > 0 and number <= self.ranges[at - 1][1]

    def __iter__(self) -> Iterator[int]:
        """Give the numbers in ascending order, one at a time."""
        for low, high in self.ranges:
            yield from range(low, high + 1)

    def __str__(self) -> str:
        """Return the text form, which ``parse`` reads back."""
        return ",".join(
            str(low) if low == high else f"{low}-{high}" for low, high in self.ranges
        )

    def require_addable(self) -> None:
        """Raise ``ValueError`` where there are too many to add at once."""
        if self.count > MAX_ADDED:
            message = (
                f"{shortened(str(self))} covers {self.count:,} machines; "
                f"at most {MAX_ADDED:,} can be added at once"
            )
            raise ValueError(message)
