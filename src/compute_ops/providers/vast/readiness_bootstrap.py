#!/usr/bin/env python3
# Wait for a new rental to answer ssh and record the key it first presented.
"""Intent, wait, connection evidence and key evidence are four separate steps."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.instance_access import Access
from compute_ops.core.openssh_options import HostKeyTrust
from compute_ops.core.pin_bootstrap import (
    begin_bootstrap,
    record_connection,
    settle_bootstrap,
)
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.readiness import wait_until_ready

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.ssh_transport import SshTransport
    from compute_ops.core.state.pin_evidence import PinFile
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.vast_client import VastClient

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
