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


@dataclass(frozen=True, slots=True)
class Unlabelled:
    """No instance matched, and these have no label, so one could still be it."""

    ids: tuple[str, ...]

    def describe(self, provider: str) -> str:
        """Name the unlabelled instances and say what lets the check finish."""
        names = ", ".join(f"{provider}:{native}" for native in self.ids)
        return (
            f"no instance carries the label, but these instances have none: {names}; "
            f"label or remove them in the {provider.capitalize()} console so that "
            f"the check can finish"
        )


type LookupResult[T] = ExactMatch[T] | CompleteNegative | Inconclusive | Unlabelled


def observe_label[T](
    records: Iterable[T],
    label: str,
    label_of: Callable[[T], str | None],
    *,
    complete: bool,
    unlabelled_id: Callable[[T], str] | None,
) -> LookupResult[T]:
    """Resolve a label from one observation of an account.

    With ``unlabelled_id``, one exact match stands although other records have no
    label, and without a match those records are named. With None, any record
    without a label leaves the whole observation undecided.
    """
    match: ExactMatch[T] | None = None
    hidden: list[T] = []
    for record in records:
        reported = label_of(record)
        if reported is None:
            hidden.append(record)
            continue
        if reported != label:
            continue
        if match is not None:
            return Inconclusive.AMBIGUOUS_MATCH
        match = ExactMatch(record)
    if not complete:
        return Inconclusive.INCOMPLETE_INVENTORY
    if hidden and unlabelled_id is None:
        return Inconclusive.LABELS_UNAVAILABLE
    if match is None and hidden and unlabelled_id is not None:
        return Unlabelled(tuple(unlabelled_id(record) for record in hidden))
    return CompleteNegative() if match is None else match
