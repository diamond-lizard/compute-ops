#!/usr/bin/env python3
# Describe one managed component and its supported mount crossing operation.
"""Keep case data separate from the child process that mounts and observes it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

type Step = Callable[[Path], str]
type Locate = Callable[[Path], Path]


@dataclass(frozen=True, slots=True)
class Kept:
    """A preserved location, less entries a confirming read may create."""

    locate: Locate
    volatile: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Case:
    """The component, operation and exact observation required by a case.

    A refusal must name the target in the pre-open crossing check; `outcome`
    instead requires an exact result for cases that must not refuse.
    """

    target: Locate
    action: Step
    outcome: str | None = None
    expected: tuple[str, ...] = ()
    prepare: Callable[[Path], None] | None = None
    control: str | None = "ok"
    preserved: tuple[Kept, ...] = ()
    opens: tuple[tuple[str, str], ...] = ()


def at(*parts: str) -> Locate:
    """Resolve a component below the state root, or beside it with `..`."""
    return lambda root: root.joinpath(*parts)
