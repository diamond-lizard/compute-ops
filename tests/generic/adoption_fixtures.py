#!/usr/bin/env python3
# Build real disposable sites, attempts and operators for manual adoption tests.
"""Rentals and records come from the public effects; only answers are scripted."""

import io
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

import pytest
from adoption_support import LABEL, FakePort
from attempt_support import FRESH, POLICY
from destroy_recovery_support import restore
from destroy_support import site
from fake_terminal import FakeTerminal
from rental_fixtures import running
from state_fixtures import ScriptedOwner

from compute_ops.core.adopt import adopt
from compute_ops.core.adoption_types import Adoption, AdoptRequest
from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.adoption_types import AdoptionResult
    from compute_ops.core.state.attempts import Attempt


@dataclass(slots=True)
class Operator:
    """Answer each question after running an optional action; None ends input."""

    reply: str | None = "yes"
    during: Callable[[], object] | None = None
    asked: int = 0
    shown: io.StringIO = field(default_factory=io.StringIO)

    def __call__(self, _: str) -> str:
        """Count the question, act while the operator thinks, then answer."""
        self.asked += 1
        if self.during is not None:
            self.during()
        if self.reply is None:
            raise EOFError
        return self.reply

    def confirmation(self, *, terminal: bool = True) -> Confirmation:
        """Return a confirmation asking this operator, with or without a tty."""
        stream = FakeTerminal() if terminal else io.StringIO()
        return Confirmation(ask=self, output=self.shown, input_stream=stream)


def named(kind: ResourceKind, native_id: str, provider: str = "vast") -> AdoptRequest:
    """Name one explicit kind and qualified opaque ID."""
    return AdoptRequest(kind, ResourceId(provider, native_id))


def run(
    place: Site, port: FakePort, request: AdoptRequest, ask: Confirmation
) -> AdoptionResult:
    """Adopt through the real flow against the site's real state."""
    return adopt(Adoption(place.access, port, ask), request)


def unresolved(place: Site, kind: ResourceKind, prefix: str = POLICY.prefix) -> Attempt:
    """Leave one unclear creation attempt of this kind, as an ambiguous reply does."""
    base = FRESH if kind is ResourceKind.VOLUME else POLICY
    with running(place.bound, replace(base, prefix=prefix)) as run_:
        run_.unclear()
        return run_.attempt


def restored_other(parent: Path, kind: ResourceKind) -> tuple[Site, Attempt]:
    """Restore an unclear attempt that another tool identity labelled."""
    place = site(parent)
    attempt = unresolved(place, kind, "olderprefix")
    restore(place)
    return place, attempt


def unanswered(place: Site, *, given_in_advance: bool) -> tuple[int, str]:
    """Refuse with no usable answer; return the verifier's calls and what was shown."""
    owners, out = ScriptedOwner(), io.StringIO()
    counted = replace(place, access=replace(place.access, verify=owners))
    ask = Confirmation(given_in_advance=given_in_advance, output=out)
    ask = replace(ask, input_stream=io.StringIO())
    port = FakePort({(ResourceKind.VOLUME, "11"): LABEL})
    with pytest.raises(StateError, match="interactive answer"):
        run(counted, port, named(ResourceKind.VOLUME, "11"), ask)
    return owners.calls, out.getvalue()
