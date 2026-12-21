#!/usr/bin/env python3
# Script a provider-neutral market, ports and volume choices for selection tests.
"""Fakes answer from plain values and record each call; none of them spends."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from rental_selection_support import EXISTING, PROVIDER, key, mounted, offer, volume
from rental_selection_terms_support import ASK, FakeVolumes, refusal
from state_support import ACCOUNT

from compute_ops.core.rental_selection_ports import SelectionPorts
from compute_ops.core.rental_selection_types import Basis
from compute_ops.core.rental_selection_volume import volume_choice
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.rental_selection_types import (
        Refusal,
        RentalSelection,
        VolumeChoice,
    )
    from compute_ops.providers.base.provider_quotes import Quote
    from compute_ops.providers.base.verified_account import VerifiedAccount

USE = replace(ASK, policy=mounted(existing=EXISTING))
NEW = replace(ASK, policy=mounted(), new_volume_gb=128)
BASIS = Basis("USD", None, frozenset())
BUSY = volume(attached_instances=(ResourceId(PROVIDER, "5"),))


@dataclass(slots=True)
class Market:
    """Instance quote, account and keys answered from values; calls recorded."""

    quote: Quote = field(default_factory=offer)
    account: VerifiedAccount | ProviderFailure = ACCOUNT
    registered: tuple[str, ...] = (key("a"),)
    configured: str = key("a")
    failing: bool = False
    calls: list[str] = field(default_factory=list)

    def get_quote(self, handle: str, _need: object) -> Quote:
        """Answer the scripted quote, recording what was asked."""
        self.calls.append(f"quote {handle}")
        return self.quote

    def check_access(self) -> VerifiedAccount | ProviderFailure:
        """Answer the scripted account evidence."""
        self.calls.append("access")
        return self.account

    def list_ssh_keys(self) -> tuple[str, ...]:
        """Answer the registered keys, or fail like a lost connection."""
        self.calls.append("keys")
        if self.failing:
            raise ProviderCallError(ProviderFailure(FailureCause.NETWORK), "lost")
        return self.registered

    def read_key(self) -> str:
        """Answer the configured public key."""
        return self.configured


def selection_ports(
    market: Market,
    fake: FakeVolumes | None = None,
    *,
    volatile: frozenset[str] = frozenset(),
    supports: bool = True,
) -> SelectionPorts:
    return SelectionPorts(
        name=PROVIDER,
        supports_volumes=supports,
        check_access=market.check_access,
        get_quote=market.get_quote,
        list_ssh_keys=market.list_ssh_keys,
        read_key=market.read_key,
        volumes=fake.ports() if fake else None,
        volatile=volatile,
    )


def choose(
    fake: FakeVolumes,
    request: RentalSelection = USE,
    basis: Basis = BASIS,
    fresh: ResourceId | None = None,
) -> VolumeChoice | None:
    return volume_choice(fake.ports(), request, offer(), basis, fresh)


def refused(
    fake: FakeVolumes, request: RentalSelection = USE, basis: Basis = BASIS
) -> Refusal:
    return refusal(lambda: choose(fake, request, basis))
