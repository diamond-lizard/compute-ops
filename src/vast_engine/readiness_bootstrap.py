#!/usr/bin/env python3
# Wait for a new rental to answer ssh and record the key it first presented.
"""Intent, wait, connection evidence and key evidence are four separate steps."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.instance_access import Access
from vast_engine.openssh_options import HostKeyTrust
from vast_engine.pin_bootstrap import (
    begin_bootstrap,
    record_connection,
    settle_bootstrap,
)
from vast_engine.readiness import wait_until_ready
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.rental_run import RentalRun
    from vast_engine.ssh_target import SshTarget
    from vast_engine.ssh_transport import SshTransport
    from vast_engine.state.pin_evidence import PinFile
    from vast_engine.state.pin_files import Reader
    from vast_engine.state.resources import Resource
    from vast_engine.vast_client import VastClient
    from vast_engine.waiting import Waiting

type TransportFor = Callable[[Path, HostKeyTrust], SshTransport]


@dataclass(frozen=True, slots=True)
class Wiring:
    """What the bootstrap is given: transport factory, bounded wait, key reader."""

    transport_for: TransportFor
    waiting: Waiting
    reader: Reader


def bootstrap_ready(
    client: VastClient,
    run: RentalRun,
    instance: Resource,
    target: SshTarget,
    wiring: Wiring,
) -> PinFile:
    """Trust the instance's first key, only while its committed intent is pending.

    The transport factory builds a transport around the validated slot path;
    the trust it is asked for is always the first-use one, never the wiring's
    choice. The wait runs with no connection or grant held; the connection and
    the key are then recorded in their own transactions.
    """
    if target.instance != instance.target.identity:
        message = "The connection target is not the recorded instance"
        raise StateError(message)
    boot = begin_bootstrap(run, instance, target.endpoint)
    transport = wiring.transport_for(boot.known_hosts, HostKeyTrust.BOOTSTRAP)
    access = Access(transport, target)
    wait_until_ready(client, access, wiring.waiting)
    record_connection(run, boot)
    return settle_bootstrap(run, boot, wiring.reader)
