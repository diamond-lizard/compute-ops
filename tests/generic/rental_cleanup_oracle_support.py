#!/usr/bin/env python3
# State independently what bounded failed-rental cleanups must do, with make pytest.
"""Pure rules from the specification; no production decision code is consulted."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rental_cleanup_cases_support import Case

type Key = tuple[str, str]
VOLUME: Key = ("volume", "11")


@dataclass(slots=True)
class Sim:
    """What a perfect cleanup has done so far to the provider and the ledger."""

    case: Case
    live: set[Key]
    kills: list[str]
    sends: list[Key] = field(default_factory=list)
    used: dict[str, int] = field(default_factory=lambda: {"instance": 0, "volume": 0})
    known: bool = False
    begun: bool = False
    owed: bool = False  # a run died on an instance delete, so no reply is on record
    answered: bool = False  # some volume delete got a reply
    vsend: int = 0


def seen(s: Sim) -> bool:
    """Say whether a label lookup now finds the hidden instance."""
    shown = {"now": True, "after": s.vsend > 0, "never": False}[s.case.show]
    return shown and any(kind == "instance" for kind, _ in s.live)


def hit(s: Sim, key: Key) -> str:
    """Spend one charged try; 'kill' when the run dies on it, else 'again'."""
    s.used[key[0]] += 1
    kill = s.kills.pop(0) if s.kills else ""
    s.owed = bool(kill) if key[0] == "instance" else s.owed
    s.answered = s.answered or (key[0] == "volume" and not kill)
    if kill == "before":
        return "kill"
    s.sends.append(key)
    s.vsend += key[0] == "volume"
    busy = s.case.occupied or any(k == "instance" for k, _ in s.live)
    if key[0] == "instance" or not busy:
        s.live.discard(key)
    return "kill" if kill == "after" else "again"


def volume_step(s: Sim) -> str:
    """Spend a volume try; an instance seen first goes before it."""
    if not s.known and seen(s):
        s.known = True
        return "again"
    return hit(s, VOLUME) if s.used["volume"] < 3 else "idle"


def step(s: Sim) -> str:
    """Pick the next move: instance first, then only a rental's own volume."""
    inst = ("instance", s.case.inst or "")
    if s.known and (inst in s.live or (s.owed and s.used["instance"] < 3)):
        return hit(s, inst) if s.used["instance"] < 3 else "idle"
    if s.case.policy != "fresh" or (VOLUME not in s.live and s.answered):
        return "idle"
    return volume_step(s)


def adopt(s: Sim) -> bool:
    """Take a late exact match at the final label check, once."""
    if s.known or not seen(s):
        return False
    s.known = True
    return True


def sweep(s: Sim, *, covered: bool) -> None:
    """One cleanup call; an uncovered first look keeps an unlinked fresh volume."""
    if s.case.policy == "fresh" and not (s.known or covered or s.begun):
        if not seen(s):
            return
        s.known = True
    s.begun = True
    move = step(s)
    while move == "again" or (move == "idle" and adopt(s)):
        move = step(s)


def expected(case: Case) -> Sim:
    """Run every call the case makes: the first, then one per interruption."""
    live: set[Key] = set() if case.policy == "none" else {VOLUME}
    if case.inst:
        live.add(("instance", case.inst))
    s = Sim(case, live, list(case.kills))
    for run in range(len(case.kills) + 1):
        sweep(s, covered=case.wait == "neg" and run == 0)
    return s
