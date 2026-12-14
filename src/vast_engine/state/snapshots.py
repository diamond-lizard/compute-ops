#!/usr/bin/env python3
# Bracket external observations with short, independent installation reads.
"""Never join provider results or pin evidence across installations."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp, stamp


@dataclass(frozen=True, slots=True)
class LocalEvidence:
    """Local comparison facts, not permission to spend or trust an endpoint."""

    observed: Stamp
    bindings: tuple[tuple[str, str], ...]
    pins: tuple[tuple[int, bytes | None], ...]

    def require_current(self, current: "LocalEvidence") -> None:
        """Discard stale evidence, including equal counters on distinct installs."""
        if self != current:
            message = "Installation or local evidence changed; refresh observations"
            raise StateError(message)


def local_evidence(root: Path, slots: tuple[int, ...] = ()) -> LocalEvidence:
    """Materialise accounts and selected pins without keeping a handle open."""
    with installation(root) as tree:
        with snapshot(tree.path) as db:
            observed = stamp(db)
            bindings = tuple(
                db.execute("SELECT provider, account_id FROM binding ORDER BY provider")
            )
        pins = tuple((slot, tree.pin(slot)) for slot in slots)
    return LocalEvidence(observed, bindings, pins)


def bracket[T](
    root: Path,
    observe: Callable[[LocalEvidence], T],
    *,
    slots: tuple[int, ...] = (),
) -> tuple[LocalEvidence, T]:
    """Return only consistent results; callers decide whether to refresh or stop."""
    before = local_evidence(root, slots)
    result = observe(before)
    before.require_current(local_evidence(root, slots))
    return before, result
