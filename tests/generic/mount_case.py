#!/usr/bin/env python3
# Describe one managed component and its supported mount crossing operation.
"""Keep case data separate from the child process that mounts and observes it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

type Step = Callable[[Path], str]
type Locate = Callable[[Path], Path]
type Seen = tuple[str, str]
type Rule = tuple[str, str, str]  # Audit event, path suffix and exact URI mode.


def _matches(rule: Rule, seen: Seen) -> bool:
    """Parse the URI: SQLite applies the last `mode`, so allow exactly one."""
    kind, suffix, mode = rule
    event, target = seen
    uri = urlsplit(target)
    query = parse_qs(uri.query, keep_blank_values=True)
    return (
        event == kind
        and uri.scheme == "file"
        and uri.path.endswith(suffix)
        and query == {"mode": [mode]}
    )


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
    opens: tuple[Rule, ...] = ()
    wal: str | None = None  # The WAL situation the case must start from.

    def permits(self, opens: Iterable[Seen]) -> bool:
        """Allow only declared opens, and require each declared open to occur."""
        seen = list(opens)
        allowed = all(any(_matches(rule, item) for rule in self.opens) for item in seen)
        used = all(any(_matches(rule, item) for item in seen) for rule in self.opens)
        return allowed and used


def at(*parts: str) -> Locate:
    """Resolve a component below the state root, or beside it with `..`."""
    return lambda root: root.joinpath(*parts)
