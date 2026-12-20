"""An exact lookup reports its evidence, not an ambiguous optional match."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable


@dataclass(frozen=True, slots=True)
class ExactMatch[T]:
    """One record was identified by the exact requested key."""

    value: T


@dataclass(frozen=True, slots=True)
class CompleteNegative:
    """A complete observation found no match; not a prediction about later reads."""


class Inconclusive(StrEnum):
    """An observation cannot establish a unique match or complete negative."""

    LABELS_UNAVAILABLE = "labels_unavailable"
    AMBIGUOUS_MATCH = "ambiguous_match"
    INCOMPLETE_INVENTORY = "incomplete_inventory"
    FAILED_READ = "failed_read"


type LookupResult[T] = ExactMatch[T] | CompleteNegative | Inconclusive


def observe_label[T](
    records: Iterable[T],
    label: str,
    label_of: Callable[[T], str | None],
    *,
    complete: bool,
) -> LookupResult[T]:
    """Resolve a label only if the observation could rule out competing matches."""
    match: ExactMatch[T] | None = None
    hidden = False
    for record in records:
        reported = label_of(record)
        if reported is None:
            hidden = True
            continue
        if reported != label:
            continue
        if match is not None:
            return Inconclusive.AMBIGUOUS_MATCH
        match = ExactMatch(record)
    if not complete:
        return Inconclusive.INCOMPLETE_INVENTORY
    if hidden:
        return Inconclusive.LABELS_UNAVAILABLE
    return CompleteNegative() if match is None else match
