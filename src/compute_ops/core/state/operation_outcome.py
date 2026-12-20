#!/usr/bin/env python3
# Describe an operation's durable identity and progress without probing it.
"""An operation outcome is valid only when its disposition and end time agree."""

from dataclasses import dataclass

from compute_ops.core.state.schema import StateError


@dataclass(frozen=True, slots=True)
class Outcome:
    """Durable identity and progress, including a proven historical outcome."""

    op_id: str
    provider: str
    origin: str
    purpose: str
    stage: str
    disposition: str
    ended_at: int | None

    @property
    def terminal(self) -> bool:
        """Reject contradictions rather than converting them into activity."""
        ended = self.disposition in ("successful", "failed", "retired")
        if ended != (self.ended_at is not None):
            message = "Inconsistent operation outcome; inspect local state"
            raise StateError(message)
        return ended
