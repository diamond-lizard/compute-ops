#!/usr/bin/env python3
# Run a volume rental's readiness over the Vast adapter's own reads.
"""Real state and adapter; HTTP and ssh are scripted, and time is fake."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import MOUNT, POLICY
from bootstrap_support import run_of, target_of
from fake_client import scripted_client
from fake_openssh import FakeOpenSsh
from readiness_fakes import World, ports_for
from rental_fixtures import running
from state_fixtures import bind
from unheeded_support import unheeded
from vast_rental_wire_support import RUNNING, Wire, answer

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.state.rental import MountLevel
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.rental_adapter_readiness import Reach
from compute_ops.providers.vast.rental_adapter_runtime import Runtime

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from compute_ops.core.state.readiness import Readiness
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

VOLUME, PATH = ResourceId("vast", "11"), "/data"
READ = "cat /proc/self/mountinfo"


class Listed(Wire):
    """A rental wire which also lists volume 11 with scripted users."""

    users: list[object]

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the volume listing here and every other route as a rental."""
        if not request.url.split("?")[0].endswith("/api/v0/volumes/"):
            return super().send(request)
        self.requests.append(request)
        row = {"id": 11, "machine_id": 20, "instances": self.users}
        return answer({"volumes": [row]})


class GuestSsh(FakeOpenSsh):
    """An instance whose mount table holds the volume path from ``root``."""

    root = "/volumes/V.11/_data"

    def ssh(self, command: Sequence[str]) -> CommandResult:
        """Print the table for the mount read; connect as usual otherwise."""
        said = super().ssh(command)
        if said.status != 0 or command[-1] != READ:
            return said
        line = f"36 25 8:4 {self.root} {PATH} rw - xfs /dev/sda4 rw\n"
        return CommandResult(0, line, "")

    def mount_reads(self) -> int:
        """Return how often the mount table was read."""
        return sum(command[-1] == READ for command in self.commands)


def linked(info: object = None, users: Sequence[object] = ()) -> Listed:
    """List ``info`` as the instance's volumes and ``users`` as the volume's."""
    wire = Listed()
    wire.users = list(users)
    wire.record = {**RUNNING, "label": "rented", "volume_info": info}
    return wire


def ready(
    tmp_path: Path,
    ssh: GuestSsh,
    wire: Listed,
    required: MountLevel = MountLevel.EXACT,
    verify: AccountVerifier | None = None,
) -> Readiness:
    """Make one volume rental ready over what ``wire`` lists."""
    bound = bind(tmp_path)
    proven = verify or (lambda _: bound.account)
    runtime = Runtime(scripted_client(wire), proven, bound.root)
    attachment = replace(MOUNT, path=PATH, existing=VOLUME, level=required)
    with running(bound, replace(POLICY, attachment=attachment)) as run:
        instance = run.confirm("4242")
        target = target_of(instance)
        base = ports_for(World(fake=ssh), lambda: target)
        key, reader = target.private_key_path, base.boot.reader
        reach = Reach(runtime, key, base.waiting, ssh, reader)
        real = reach.ports(instance, unheeded)
        ports = replace(base, volumes=real.volumes, guest=real.guest)
        return ready_rental(run_of(run), instance, lambda _: target, ports)
