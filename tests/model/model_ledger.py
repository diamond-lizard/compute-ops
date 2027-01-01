#!/usr/bin/env python3
# Keep what the lifecycle sequences may and may not send, with make check-model.
"""A small independent model: no product code is imported or consulted."""

from collections import Counter
from dataclasses import dataclass, field

type Key = tuple[str, str]
TRIES = 3


@dataclass(slots=True)
class Ledger:
    """What the operator consented to and what is still unknown at the provider."""

    uncertain: set[str] = field(default_factory=set)
    labels: set[str] = field(default_factory=set)
    preexisting: set[Key] = field(default_factory=set)
    rented: set[Key] = field(default_factory=set)
    retired: set[Key] = field(default_factory=set)
    cleanup: dict[Key, int] = field(default_factory=dict)
    explicit: dict[Key, int] = field(default_factory=dict)
    recovering: bool = False
    violations: list[str] = field(default_factory=list)
    reached: Counter[str] = field(default_factory=Counter)

    def create(self, label: str) -> None:
        """Judge one create request as it leaves."""
        if self.uncertain:
            self.violations.append("create sent while an earlier one is uncertain")
        if label in self.labels:
            self.violations.append("the same create was sent twice")
        self.labels.add(label)

    def grant(self, key: Key) -> None:
        """Take an explicit confirmation; a spent budget gets a new one only here."""
        if self.explicit.get(key, TRIES) >= TRIES:
            self.explicit[key] = 0

    def delete(self, origin: str, key: Key) -> None:
        """Judge one charged delete request against the consent which covers it."""
        if origin == "cleanup":
            self._require_rented(key)
            self._spend(self.cleanup, key)
        elif origin == "advance" and self.recovering:
            self.violations.append(f"advance consent acted during recovery: {key}")
        elif key in self.explicit:
            # A confirmation continues a cleanup budget which is still open.
            begun = 0 < self.cleanup.get(key, 0) < TRIES
            self._spend(self.cleanup if begun else self.explicit, key)
        else:
            self.violations.append(f"{origin} sent without live consent: {key}")

    def acknowledged(self, key: Key) -> None:
        """End every consent on an acknowledged delete: only a new one sends."""
        self.cleanup[key] = self.explicit[key] = TRIES

    def _require_rented(self, key: Key) -> None:
        if key not in self.rented:
            old = key in self.preexisting
            what = "a pre-existing resource" if old else "without live consent"
            self.violations.append(f"cleanup deleted {what}: {key}")

    def _spend(self, book: dict[Key, int], key: Key) -> None:
        book[key] = book.get(key, 0) + 1
        if book[key] > 1:
            self.reached["I3 a further delete on a partly used budget"] += 1
        if book[key] > TRIES:
            self.violations.append(f"more delete tries than consented: {key}")

    def charged(self, authority: str, key: Key, used: int) -> None:
        """Compare a pending saved deletion with the requests seen for its consent."""
        book = self.cleanup if authority == "failed_rental" else self.explicit
        if used < book.get(key, 0):
            self.violations.append(f"consumed delete tries were reset: {key}")

    def restored(self, uncertain: frozenset[str], consented: frozenset[Key]) -> None:
        """Take the installed snapshot: every earlier consent is retired for good."""
        if self.uncertain - uncertain:
            self.violations.append("restore discarded an uncertain create")
        self.uncertain = set(uncertain)
        self.retired |= consented
        self.rented.clear()
        self.cleanup.clear()
        self.explicit.clear()
        self.recovering = True

    def kept(self, volume: Key) -> None:
        """End every consent on a rental volume when its instance is adopted."""
        self.rented.discard(volume)
        self.cleanup.pop(volume, None)
        self.explicit.pop(volume, None)

    def retained(self, key: Key, label: str) -> None:
        """Adoption keeps the resource: its creation is known, its cleanup ends."""
        self.rented.discard(key)
        self.uncertain.discard(label)
