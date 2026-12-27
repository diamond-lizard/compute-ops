#!/usr/bin/env python3
# Imported by forgetting: what one ID led to.
"""The target's records, those mixed in with them and its host-key entries."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.state.instance_records import Key, Row


@dataclass(frozen=True, slots=True)
class Records:
    """What one ID leads to.

    ``others`` are records of other instances which share an ID with the target
    and are kept. ``keys`` are the host-key entries which go with the target.
    """

    provider: str
    named: str
    target: Row | None
    others: tuple[Row, ...]
    keys: tuple[Key, ...]

    @property
    def ids(self) -> frozenset[str]:
        """Return every ID found in any of these records."""
        rows = (*self.others, *([] if self.target is None else [self.target]))
        found = {key.instance_id for key in self.keys} | {self.named}
        return frozenset(found.union(*(row.ids for row in rows)))

    @property
    def borrowed(self) -> bool:
        """Say whether another record claims the ID the target's attempt names."""
        made = None if self.target is None else self.target.made_id
        return made is not None and any(made in row.claims for row in self.others)

    @property
    def closing(self) -> frozenset[str]:
        """Return the IDs whose open deletions go with the target.

        Its record's own ID, and its attempt's unless another record claims that.
        An ID found only in a host-key entry is not one of them.
        """
        if self.target is None:
            return frozenset()
        made = self.target.made_id
        own = {self.target.native_id}
        if made is not None and not self.borrowed:
            own.add(made)
        return frozenset(own)

    @property
    def contradictory(self) -> bool:
        """Say whether these records disagree or are mixed with another's.

        An interrupted host-key removal alone is neither.
        """
        if self.target is None:
            return any(key.state == "active" for key in self.keys)
        return bool(self.others) or not self.target.consistent
