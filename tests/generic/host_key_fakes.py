#!/usr/bin/env python3
# Script the provider, account verifier and observed endpoint for host-key tests.
"""Each fake records which real locks another process would find taken."""

import fcntl
import os
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from fake_transport import ScriptedTransport

from compute_ops.core.state.layout_entries import GUARD
from compute_ops.core.state.locks import WriterBusyError, writer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class Held:
    """Whether the writer lock and the installation guard were taken at a call."""

    writer: bool
    guard: bool


FREE = Held(writer=False, guard=False)
OWNED = Held(writer=True, guard=False)


def held(root: Path) -> Held:
    """Probe both real locks without keeping either; a taken guard has any holder."""
    fd = os.open(root / GUARD, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            guard = True
        else:
            guard = False
    finally:
        os.close(fd)
    try:
        with writer(root):
            pass
    except WriterBusyError:
        return Held(writer=True, guard=guard)
    return Held(writer=False, guard=guard)


class Transport(ScriptedTransport):
    """Scripted provider answers, each given while the locks are probed."""

    def __init__(self, root: Path, answers: list[HttpResponse]) -> None:
        """Remember the root to probe and the answers to give."""
        super().__init__(answers)
        self.root = root
        self.probes: list[Held] = []

    def send(self, request: HttpRequest) -> HttpResponse:
        """Probe the locks, then answer from the script."""
        self.probes.append(held(self.root))
        return super().send(request)


@dataclass(slots=True)
class Verifier:
    """The account proof for each call, with the locks probed at each call."""

    root: Path
    replies: list[VerifiedAccount | None]
    clients: list[VastClient] = field(default_factory=list)
    probes: list[Held] = field(default_factory=list)

    def __call__(self, client: VastClient) -> VerifiedAccount | None:
        """Record the client and give the next proof, repeating the last."""
        self.probes.append(held(self.root))
        self.clients.append(client)
        return self.replies[min(len(self.clients), len(self.replies)) - 1]


@dataclass(slots=True)
class Observer:
    """The record the endpoint presents, one answer per call, repeating the last."""

    root: Path
    answers: list[bytes]
    calls: list[tuple[str, int]] = field(default_factory=list)
    probes: list[Held] = field(default_factory=list)

    def __call__(self, host: str, port: int) -> bytes:
        """Record the endpoint asked and answer, probing the locks first."""
        self.probes.append(held(self.root))
        self.calls.append((host, port))
        return self.answers[min(len(self.calls), len(self.answers)) - 1]
