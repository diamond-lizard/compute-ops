#!/usr/bin/env python3
# Compose the internal typed Vast rental over core.rent, with no owner of its own.
"""Borrowed client, injected live verifier; real setup stays gated elsewhere."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.rent import rent
from compute_ops.core.rent_delivery_types import DeliveryPorts
from compute_ops.core.rent_types import Preflight, RentPorts
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.core.settle_attempt import Session
from compute_ops.providers.base.provider_failures import ProviderFailure
from compute_ops.providers.vast.create_attempt_lookup import VastAttemptLookup
from compute_ops.providers.vast.destroy_resume import vast_resolver
from compute_ops.providers.vast.rental_adapter_market import Market
from compute_ops.providers.vast.rental_adapter_readiness import Reach
from compute_ops.providers.vast.rental_adapter_runtime import PROVIDER, Runtime
from compute_ops.providers.vast.settle_flow import VastLookup

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.rent_types import Askers, RentRequest, RentResult
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state_access import StateAccess
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class VastRentalWiring:
    """Everything injected: client, verifier, key, time, runner and pin reader."""

    client: VastClient
    verify: AccountVerifier
    read_key: Callable[[], str]
    private_key_path: Path
    waiting: Waiting
    runner: CommandRunner
    reader: Reader


def _resolved(run: Runtime, provider: str) -> Resolved | None:
    """Pair the deletion port with an account proven now; foreign providers never."""
    if provider != PROVIDER:
        return None
    proof = run.check_access()
    if isinstance(proof, ProviderFailure):
        return None
    return vast_resolver(run.client, proof)(provider)


def rental_ports(
    wiring: VastRentalWiring, run: Runtime, bound: StateAccess
) -> RentPorts:
    """Wire selection, delivery, recovery and settlement over one client."""
    client, waiting, reader = wiring.client, wiring.waiting, wiring.reader
    lookup = VastAttemptLookup(client)
    reach = Reach(run, wiring.private_key_path, waiting, wiring.runner, reader)

    def adapter(provider: str) -> Adapter | None:
        found = _resolved(run, provider)
        return None if found is None else Adapter(found, lookup)

    def settle(provider: str) -> Session | None:
        return Session(bound, VastLookup(client)) if provider == PROVIDER else None

    pre = Preflight(
        Market(client).selection(run, wiring.read_key),
        lambda provider: _resolved(run, provider),
        Ports(adapter, reader, waiting.sleep),
        None,
        waiting.sleep,
    )
    delivery = DeliveryPorts(
        run.send_volume,
        run.send_instance,
        lookup,
        waiting,
        reach.ports,
        reader,
        reach.pending,
        lambda proof: vast_resolver(client, proof)(proof.provider),
    )
    return RentPorts(pre, delivery, settle)


def rent_vast(
    wiring: VastRentalWiring, access: StateAccess, request: RentRequest, askers: Askers
) -> RentResult:
    """Rent through core.rent with owner proof taken only from the same client."""
    run = Runtime(wiring.client, wiring.verify, access.root)
    bound = run.bound(access)
    return rent(bound, request, rental_ports(wiring, run, bound), askers)
