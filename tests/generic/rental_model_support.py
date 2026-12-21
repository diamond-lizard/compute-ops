#!/usr/bin/env python3
# Name the finite create outcomes and predict what each leaves, with make pytest.
"""The table says what each outcome means; no product code is consulted."""

from dataclasses import dataclass
from enum import StrEnum

type Pair = tuple[str, str]


class Killed(BaseException):
    """A hard interruption that nothing may swallow."""


class Out(StrEnum):
    """What one create stage of a rent can come to."""

    OK = "ok"
    REFUSED = "refused"
    RATE_OK = "rate-then-ok"
    RATE_EXHAUSTED = "rate-exhausted"
    LOST = "lost-negative"
    LOST_UNREAD = "lost-unreadable"
    LOST_MATCH = "lost-then-found"
    KILLED = "killed-in-send"
    UNSENT = "crash-before-send"


type Script = tuple[Out, ...]


@dataclass(frozen=True, slots=True)
class Rule:
    """Attempt states, requests that left the process and resources one leaves."""

    states: tuple[str, ...]
    sent: int
    made: int = 0


RULES = {
    Out.OK: Rule(("confirmed",), 1, 1),
    Out.REFUSED: Rule(("abandoned",), 1),
    Out.RATE_OK: Rule(("abandoned", "confirmed"), 2, 1),
    Out.RATE_EXHAUSTED: Rule(("abandoned", "abandoned"), 2),
    Out.LOST: Rule(("unclear",), 1),
    Out.LOST_UNREAD: Rule(("unclear",), 1),
    Out.LOST_MATCH: Rule(("confirmed",), 1, 1),
    Out.KILLED: Rule(("unclear",), 1),
    Out.UNSENT: Rule(("unconfirmed",), 0),
}


def predict(*, fresh: bool, script: Script) -> tuple[list[Pair], int, int]:
    """Return the attempts, requests sent and resources a rent must leave."""
    pairs: list[Pair] = []
    sent = made = 0
    for stage, out in enumerate(script):
        kind = "volume" if fresh and stage == 0 else "instance"
        pairs += [(kind, state) for state in RULES[out].states]
        sent, made = sent + RULES[out].sent, made + RULES[out].made
    return pairs, sent, made


def blocked(pairs: list[Pair]) -> bool:
    """Say whether any attempt still holds a resource or an unknown charge."""
    return any(state != "abandoned" for _, state in pairs)


def scripts(*, fresh: bool) -> list[Script]:
    """List every bounded rent: later stages only follow a made resource."""
    first = [(out,) for out in Out if not RULES[out].made]
    made = [out for out in Out if RULES[out].made]
    if not fresh:
        return [(out,) for out in Out]
    return first + [(out, nxt) for out in made for nxt in Out]


type Trace = tuple[bool, Script, Script]


def name(trace: Trace) -> str:
    """Name the policy and every stage outcome, rent by rent."""
    steps = ">".join("+".join(out.value for out in s) for s in trace[1:])
    return ("fresh:" if trace[0] else "plain:") + steps


def traces() -> list[Trace]:
    """Enumerate every bounded first rent and the probes a second may try."""
    found: list[Trace] = []
    for fresh in (False, True):
        probes = [(Out.OK,) * (2 if fresh else 1), (Out.LOST,)]
        for first in scripts(fresh=fresh):
            free = not blocked(predict(fresh=fresh, script=first)[0])
            found += [(fresh, first, p) for p in probes[: 2 if free else 1]]
    return found
