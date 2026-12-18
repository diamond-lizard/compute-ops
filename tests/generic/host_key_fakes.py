#!/usr/bin/env python3
# Script the provider, account verifier and observed endpoint for host-key tests.
"""Each fake takes and drops the real writer, so a lock held during a call fails."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from fake_transport import ScriptedTransport

from vast_engine.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.http_types import HttpRequest, HttpResponse
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.vast_client import VastClient


def free(root: Path) -> None:
    """Take and drop the real writer; a busy writer raises."""
    with writer(root):
        pass


class Transport(ScriptedTransport):
    """Scripted provider answers, each given while the writer is free."""

    def __init__(self, root: Path, answers: list[HttpResponse]) -> None:
        """Remember the root to probe and the answers to give."""
        super().__init__(answers)
        self.root = root

    def send(self, request: HttpRequest) -> HttpResponse:
        """Probe the writer, then answer from the script."""
        free(self.root)
        return super().send(request)


@dataclass(slots=True)
class Verifier:
    """The account proof for each call, taken while the writer is free."""

    root: Path
    replies: list[VerifiedAccount | None]
    clients: list[VastClient] = field(default_factory=list)

    def __call__(self, client: VastClient) -> VerifiedAccount | None:
        """Record the client and give the next proof, repeating the last."""
        free(self.root)
        self.clients.append(client)
        return self.replies[min(len(self.clients), len(self.replies)) - 1]


@dataclass(slots=True)
class Observer:
    """The record the endpoint presents, one answer per call, repeating the last."""

    root: Path
    answers: list[bytes]
    calls: list[tuple[str, int]] = field(default_factory=list)

    def __call__(self, host: str, port: int) -> bytes:
        """Record the endpoint asked and answer while the writer is free."""
        free(self.root)
        self.calls.append((host, port))
        return self.answers[min(len(self.calls), len(self.answers)) - 1]
