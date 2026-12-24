#!/usr/bin/env python3
# Look up released labels independently of the operational attempt tables.
"""Retain permanent label evidence when an operator accepts residual uncertainty."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.providers.base.identity import ResourceKind


class ReleaseReason(StrEnum):
    """The operator's explicit answer, not the original rental consent."""

    SETTLEMENT = "settlement"
    QUIT = "quit"
    RETRY = "retry"


@dataclass(frozen=True, slots=True)
class Release:
    """Permanent evidence for exact late-arrival reports after archival."""

    attempt_id: str
    released_at: int
    reason: ReleaseReason


def released_label(
    db: sqlite3.Connection,
    provider: str,
    kind: ResourceKind,
    label: str,
) -> Release | None:
    """Find only a complete label for this provider and resource kind."""
    row = db.execute(
        "SELECT attempt_id, released_at, reason FROM attempt_release "
        "WHERE provider = ? AND kind = ? AND label = ?",
        (provider, kind.value, label),
    ).fetchone()
    return None if row is None else Release(row[0], row[1], ReleaseReason(row[2]))


type LabelKey = tuple[str, ResourceKind, str]


@dataclass(frozen=True, slots=True)
class ReleasedLabel:
    """A listed label with the permanent release evidence that matches it exactly."""

    provider: str
    kind: ResourceKind
    label: str
    release: Release


def released_labels(
    db: sqlite3.Connection, keys: Iterable[LabelKey]
) -> tuple[ReleasedLabel, ...]:
    """Look up each exact key once; never scan the table or the attempt history."""
    found: list[ReleasedLabel] = []
    for provider, kind, label in keys:
        release = released_label(db, provider, kind, label)
        if release is not None:
            found.append(ReleasedLabel(provider, kind, label, release))
    return tuple(found)


@dataclass(frozen=True, slots=True)
class Settlement:
    """Caller evidence from a locked recheck of the exact target after consent."""

    attempt_id: str
    kind: ResourceKind
    label: str
    negative: bool
    decision: ReleaseReason | None
    dismissed: bool = False  # the operator disowned the candidate
