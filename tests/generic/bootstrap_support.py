#!/usr/bin/env python3
# Build the pieces a first-use host-key bootstrap needs, on a real installation.
"""A resumed or crashed tenure differs from a first one only in what it reuses."""

from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING

from fake_waiting import FakeClock, instant_waiting
from readiness_support import account
from unheeded_support import unheeded

from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.readiness_terms import BootstrapPorts
from compute_ops.core.rental_run import RentalRun
from compute_ops.core.ssh_fingerprints import KeygenReader
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.readiness import wait_until_ready

if TYPE_CHECKING:
    from collections.abc import Callable

    from fake_openssh import FakeOpenSsh
    from rental_fixtures import Execution

    from compute_ops.core.instance_access import Access
    from compute_ops.core.openssh_options import HostKeyTrust
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount

HOST, PORT = "proxy", 100
ENDPOINT = f"{HOST}:{PORT}"


class Ticks:
    """Whole-number clock readings that count up from a given start."""

    def __init__(self, start: int) -> None:
        """Begin counting at ``start``."""
        self.ticks = count(start)

    def __call__(self) -> int:
        """Return the next reading."""
        return next(self.ticks)


def rental_run(
    owner: WriterLock, proof: VerifiedAccount, attempt: Attempt, start: int
) -> RentalRun:
    """Wrap a held writer and operation the way the rental itself would."""
    return RentalRun(owner, proof, Ticks(start), attempt)


def run_of(run: Execution) -> RentalRun:
    """Return the production rental run for a test's running rental."""
    return rental_run(run.owner, run.bound.account, run.attempt, run.now + 1)


def address(instance: ResourceId) -> SshTarget:
    """Return where to reach an instance, on the shared test address."""
    return SshTarget(instance, HOST, PORT, private_key_path=Path("/keys/vast"))


def target_of(instance: Resource) -> SshTarget:
    """Return where to reach a confirmed instance."""
    return address(instance.target.identity)


def located(found: Resource, seen: Callable[[], None], _: object) -> SshTarget:
    """Answer the endpoint after a read that returned the instance."""
    seen()
    return target_of(found)


def bootstrap_terms(
    fake: FakeOpenSsh, clock: FakeClock
) -> tuple[BootstrapPorts, Waiting, Deadline]:
    """Return first-use ports, an instant wait for ``clock`` and its stage deadline.

    The startup wait polls a client that reports the instance running. The stage
    deadline starts when this is called and spans the wait's whole budget.
    """
    client = account()

    def transport_for(path: Path, trust: HostKeyTrust) -> OpenSshTransport:
        return OpenSshTransport(path, fake, trust=trust)

    def startup(access: Access, waiting: Waiting) -> None:
        wait_until_ready(client, access, waiting, unheeded)

    ports = BootstrapPorts(transport_for, startup, KeygenReader(fake))
    waiting = instant_waiting(clock)
    return ports, waiting, Deadline(waiting.timeout_seconds, waiting.clock)
