#!/usr/bin/env python3
# Pin instance 9 and build the access a host-key replacement is given.
"""Real state, real slot file and a real writer; only the outside world is scripted."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from checked_support import ACCOUNT, kept_pin
from fake_client import scripted_client
from fake_transport import ok
from host_key_fakes import Observer, Transport, Verifier
from retrieval_support import ENDPOINT, INSTANCE_ANSWER

from compute_ops.core.state.pin_evidence import PinTarget
from compute_ops.providers.vast.host_key_types import HostKeyAccess, HostKeyRequest

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.providers.base.verified_account import VerifiedAccount

OLD, NEW = "SHA256:first", "SHA256:second"


def tick() -> int:
    """Give every commit the same later timestamp."""
    return 2_000_000_000_000_000


def line(blob: str, host: str = "[proxy]:100") -> bytes:
    """Spell a record the way the fake fingerprint reader understands it."""
    return f"{host} ssh-ed25519 {blob}\n".encode()


@dataclass(frozen=True, slots=True)
class Scene:
    """A pinned instance, the access built around it and every scripted piece."""

    held: Pinned
    access: HostKeyAccess
    transport: Transport
    verifier: Verifier
    observer: Observer
    account: VerifiedAccount

    @property
    def root(self) -> Path:
        """The installation root."""
        return self.held.bound.root

    @property
    def target(self) -> PinTarget:
        """The recorded instance, its slot and the endpoint the pin belongs to."""
        slot = self.held.instance.slot
        assert slot is not None
        return PinTarget(self.held.identity, slot, ENDPOINT)

    def request(self, old: str = OLD, new: str = NEW) -> HostKeyRequest:
        """Ask to replace ``old`` by ``new`` for the pinned instance."""
        return HostKeyRequest(self.held.identity, old, new)


@dataclass(frozen=True, slots=True)
class Pin:
    """How the recorded key came to be: restored or not, for which owner."""

    carried: bool = False
    account: VerifiedAccount = ACCOUNT


def scene(
    parent: Path,
    pin: Pin | None = None,
    *,
    observed: tuple[bytes, ...] = (line("second"),),
    replies: tuple[str, ...] = (INSTANCE_ANSWER, INSTANCE_ANSWER),
    accounts: tuple[VerifiedAccount | None, ...] | None = None,
) -> Scene:
    """Pin instance 9 (restored if ``carried``) and script what it will meet."""
    pin = Pin() if pin is None else pin
    held = kept_pin(parent, carried=pin.carried, account=pin.account)
    root = held.bound.root
    transport = Transport(root, [ok(text) for text in replies])
    verifier = Verifier(root, list((pin.account,) if accounts is None else accounts))
    observer = Observer(root, list(observed))
    work = parent / "work"
    work.mkdir(mode=0o700)
    access = HostKeyAccess(
        scripted_client(transport),
        verifier,
        root,
        tick,
        held.lookup.reader,
        observer,
        work,
    )
    return Scene(held, access, transport, verifier, observer, pin.account)
