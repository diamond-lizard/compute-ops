#!/usr/bin/env python3
# Bind a real disposable installation at an explicit root for state-backed callers.
"""First use goes through the real publisher with a scripted owner verification."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from publication_support import storage
from state_support import ACCOUNT

from vast_engine.state.database import change, snapshot
from vast_engine.state.installation import installation
from vast_engine.state.locks import writer
from vast_engine.state.operation_write import Decision
from vast_engine.state.publication import ensure_bound
from vast_engine.state.snapshots import local_evidence

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator
    from pathlib import Path

    from vast_engine.state.bindings import VerifiedAccount, VerifyOwner
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.transactions import Stamp


@dataclass(slots=True)
class ScriptedOwner:
    """Answer each verification in turn, repeating the last, and count the calls."""

    replies: tuple[VerifiedAccount | None, ...] = (ACCOUNT,)
    calls: int = field(default=0, init=False)

    def __call__(self) -> VerifiedAccount | None:
        """Return the next scripted proof; the script never runs dry."""
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        return reply


@dataclass(frozen=True, slots=True)
class Bound:
    """A published installation, the account bound to it and its first stamp."""

    root: Path
    account: VerifiedAccount
    first: Stamp


def bind(parent: Path, verify: VerifyOwner | None = None) -> Bound:
    """Publish a new installation at parent/state; the owner is verified once."""
    root = parent / "state"
    ask = ScriptedOwner() if verify is None else verify
    proofs: list[VerifiedAccount | None] = []

    def recorded() -> VerifiedAccount | None:
        proofs.append(ask())
        return proofs[-1]

    with writer(root, create=True) as owner:
        first = ensure_bound(owner, storage(parent), recorded)
    proof = proofs[0]
    assert proof is not None
    return Bound(root, proof, first)


def decided(owner: WriterLock, proof: VerifiedAccount, at: int) -> Decision:
    """Capture the latest stamp once all earlier local handles have closed."""
    return Decision(local_evidence(owner.root).observed, proof, at)


@contextmanager
def committed(
    owner: WriterLock, proof: VerifiedAccount
) -> Iterator[sqlite3.Connection]:
    """Run one stamped transaction that needs the writer but no operation."""
    expected = local_evidence(owner.root).observed
    with (
        installation(owner.root, owner) as tree,
        change(tree.path, tree, expected, proof) as db,
    ):
        yield db


@contextmanager
def viewed(root: Path) -> Iterator[sqlite3.Connection]:
    """Read a consistent snapshot without any writer."""
    with installation(root) as tree, snapshot(tree) as db:
        yield db
