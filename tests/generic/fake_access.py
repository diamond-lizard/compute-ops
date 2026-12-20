#!/usr/bin/env python3
# Give creation tests a bound disposable root, a counting clock and label echoing.
"""Scripted answers can name the label the code under test just sent."""

import json
from itertools import count
from typing import TYPE_CHECKING

from fake_transport import Answer, ScriptedTransport
from state_fixtures import Bound, ScriptedOwner, bind, viewed

from compute_ops.core.state_access import StateAccess
from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

LABEL = "@LABEL@"


class Ticks:
    """A clock that counts upward by one on every reading."""

    def __init__(self) -> None:
        """Start before the first tick."""
        self.ticks = count(1)

    def __call__(self) -> int:
        """Return the next reading."""
        return next(self.ticks)


def reopened(bound: Bound) -> StateAccess:
    """Return access to an already used root, as a later process would open it."""
    return StateAccess(bound.root, ScriptedOwner((bound.account,)), Ticks())


def access_in(parent: Path) -> tuple[StateAccess, Bound, ScriptedOwner]:
    """Publish a root below a parent and return its access with the verifier."""
    parent.mkdir(parents=True, exist_ok=True)
    bound = bind(parent)
    owner = ScriptedOwner((bound.account,))
    return StateAccess(bound.root, owner, Ticks()), bound, owner


class EchoTransport(ScriptedTransport):
    """Answers from a script, filling in the label of the latest creation sent."""

    def __init__(self, answers: Sequence[Answer]) -> None:
        """Remember no label until a creation request carrying one is sent."""
        super().__init__(answers)
        self.label = ""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Note the label, then answer with it substituted into the body."""
        body = json.loads(request.body or b"{}") if request.body else {}
        self.label = str(body.get("label") or body.get("name") or self.label)
        answer = super().send(request)
        return HttpResponse(
            answer.status, answer.body.replace(LABEL.encode(), self.label.encode())
        )


def nothing_recorded(root: Path) -> bool:
    """Return whether the installation holds no operation, attempt or resource."""
    with viewed(root) as db:
        counts = [
            db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608
            for table in ("operation", "attempt", "resource")
        ]
    return counts == [0, 0, 0]
