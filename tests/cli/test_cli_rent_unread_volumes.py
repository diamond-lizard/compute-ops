#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_unread_volumes.py
"""An unread volume list is said once and does not stop an instance-only rental."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from cli_rent_support import Machine
from cli_rent_wire import RentWire
from fake_transport import refused
from vast_rental_wire_support import answer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops import VerifiedAccount
    from compute_ops.providers.vast.http_types import HttpResponse

UNREAD = {
    "malformed": answer({"volumes": "unreadable"}),
    "403": refused(403, "forbidden", "denied"),
}
SAID = (
    "Could not check for unrecorded volumes: the volume list could not be read. "
    "One may exist and be billing; check the provider's console."
)


class Unlisted(RentWire):
    """A rental wire whose instance listing is always refused."""

    def listing(self) -> HttpResponse:
        """Refuse the instance listing."""
        return refused(403, "forbidden", "denied")


def paths(machine: Machine) -> list[str]:
    """Return the path of every request sent."""
    return [urlsplit(item.url).path for item in machine.wire.requests]


@pytest.mark.parametrize("reply", UNREAD.values(), ids=UNREAD)
def test_an_unreadable_volume_list_does_not_stop_the_rental(
    tmp_path: Path, reply: HttpResponse
) -> None:
    machine = Machine(tmp_path)
    machine.wire.volumes = reply
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert "/api/v0/volumes/" in paths(machine)
    assert machine.creates() == 1
    assert done.stderr.splitlines().count(SAID) == 1
    usual = Machine(tmp_path / "usual").run("vast:77", "--yes")
    assert usual.exit_code == 0, usual.stderr
    # Each names its own configuration file; the handoffs are otherwise alike.
    assert done.stdout == usual.stdout.replace(str(tmp_path / "usual"), str(tmp_path))


def test_a_volume_list_which_was_read_is_not_mentioned(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert "/api/v0/volumes/" in paths(machine)
    assert SAID not in done.stderr


def test_an_unreadable_instance_list_stops_without_the_volume_line(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path, wire=Unlisted())
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert "/api/v0/volumes/" in paths(machine)
    assert "The instance listing could not be read completely" in done.stderr
    assert SAID not in done.stderr
    assert machine.creates() == 0


def test_an_account_unproven_at_the_check_is_said_and_the_rental_goes_on(
    tmp_path: Path,
) -> None:
    asked: list[str] = []

    def prove(key: str) -> VerifiedAccount | None:
        asked.append(key)
        return None if len(asked) == 1 else machine.rig.bound.account

    machine = Machine(tmp_path, prove=prove)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert done.stderr.splitlines().count(SAID) == 1
    assert "/api/v0/volumes/" not in paths(machine)
    assert len(asked) > 1
    assert machine.creates() == 1
