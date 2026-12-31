#!/usr/bin/env python3
# Compose the internal typed Vast rental over core.rent, with no owner of its own.
"""Borrowed client and injected live verifier; nothing here opens a connection."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.local_programs import require_programs
from compute_ops.core.name_choice import NameSource
from compute_ops.core.rent import rent
from compute_ops.core.rent_delivery_types import DeliveryPorts
from compute_ops.core.rent_types import Preflight, RentPorts
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.providers.vast.create_attempt_lookup import VastAttemptLookup
from compute_ops.providers.vast.destroy_resume import vast_resolver
from compute_ops.providers.vast.release_volumes import volume_listing
from compute_ops.providers.vast.rental_adapter_market import Market
from compute_ops.providers.vast.rental_adapter_readiness import Reach
from compute_ops.providers.vast.rental_adapter_resolver import resolved
from compute_ops.providers.vast.rental_adapter_runtime import PROVIDER, Runtime
from compute_ops.providers.vast.report_inventory import report_inventory
from compute_ops.providers.vast.settle_flow import vast_session

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.core.rent_types import Askers, RentRequest, RentResult
    from compute_ops.core.settlement_session import Session
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state_access import StateAccess
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class VastRentalWiring:
    """Everything a Vast rental borrows from its caller."""

    client: VastClient
    verify: AccountVerifier
    read_key: Callable[[], str]
    private_key_path: Path
    waiting: Waiting
    runner: CommandRunner
    reader: Reader


def rental_ports(
    wiring: VastRentalWiring, run: Runtime, bound: StateAccess
) -> RentPorts:
    """Wire selection, delivery, recovery and settlement over one client."""
    client, waiting, reader = wiring.client, wiring.waiting, wiring.reader
    lookup = VastAttemptLookup(client)
    reach = Reach(run, wiring.private_key_path, waiting, wiring.runner, reader)

    def adapter(provider: str) -> Adapter | None:
        found = resolved(run, provider)
        return None if found is None else Adapter(found, lookup)

    listing = report_inventory(client, wiring.verify).list_instances
    session = vast_session(client, bound, listing)

    def settle(provider: str) -> Session | None:
        return session if provider == PROVIDER else None

    pre = Preflight(
        Market(client).selection(run, wiring.read_key),
        lambda provider: resolved(run, provider),
        Ports(adapter, reader, waiting.sleep, waiting.progress),
        listing,
        partial(require_programs, wiring.runner, reader),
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
        NameSource(listing, volume_listing(client), waiting.sleep),
    )
    return RentPorts(pre, delivery, settle)


def rent_vast(
    wiring: VastRentalWiring, access: StateAccess, request: RentRequest, askers: Askers
) -> RentResult:
    """Rent through core.rent with owner proof taken only from the same client."""
    run = Runtime(wiring.client, wiring.verify, access.root)
    bound = run.bound(access)
    return rent(bound, request, rental_ports(wiring, run, bound), askers)
