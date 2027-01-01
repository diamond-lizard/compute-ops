#!/usr/bin/env python3
# Imported by the rent-instance volume tests: attach volume 9 and script its faults.
"""The attach wire can also destroy the instance, so a failed rental cleans up."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from cli_rent_wire import RentWire
from composed_rental_support import bound_root
from test_cli_rent_admission import LiveMachine, attaching
from test_vast_rental_volumes import ROW
from vast_rental_wire_support import NEW, answer
from vast_volume_readiness_support import GuestSsh

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from compute_ops.core.command_runner import CommandResult
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ONE = f"/api/v0/instances/{NEW}/"


class Deleting(RentWire):
    """A rental wire whose instance can also be destroyed."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the instance delete here and every other route as a rental."""
        route = (request.method, urlsplit(request.url).path)
        if route != ("DELETE", ONE):
            return super().send(request)
        self.requests.append(request)
        self.record = None
        return answer({"success": True})


class Elsewhere(GuestSsh):
    """A guest whose only mount is not at the requested path."""

    def ssh(self, command: Sequence[str]) -> CommandResult:
        """Move the printed mount point away from the requested path."""
        said = super().ssh(command)
        moved = said.stdout.replace(" /data ", " /other ")
        return type(said)(said.status, moved, said.stderr)


def machine_for(tmp_path: Path) -> tuple[LiveMachine, str]:
    """Rent volume 9 over a wire which can also destroy the instance."""
    machine = LiveMachine(tmp_path, wire=Deleting())
    attaching(machine)
    return machine, str(bound_root(tmp_path / "live"))


def listing(machine: LiveMachine, users: list[int]) -> None:
    """List ``users`` on volume 9 once an instance exists, and nobody before."""
    wire = machine.wire

    def listed() -> None:
        found = users if wire.record else []
        wire.volumes = answer({"volumes": [{**ROW, "instances": found}]})

    wire.during = listed
