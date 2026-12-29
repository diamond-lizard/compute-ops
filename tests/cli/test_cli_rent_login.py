#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_login.py
"""A login refused just after running is retried; a lasting one says why."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from cli_rent_support import Machine
from cli_rent_wire import RentWire
from refusing_ssh import Refusing
from vast_rental_wire_support import NEW, answer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

NOTICE = (
    "Offer vast:77 accepted.\n"
    "Instance vast:4242 created. It now bills. Startup may take up to {} seconds."
)


class Deletable(RentWire):
    """A rental wire on which the rented instance can be destroyed."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Acknowledge the delete and stop listing the instance."""
        route = (request.method, urlsplit(request.url).path)
        if route != ("DELETE", f"/api/v0/instances/{NEW}/"):
            return super().send(request)
        self.requests.append(request)
        self.record = None
        return answer({"success": True})


def renting(folder: Path, ssh: Refusing) -> Machine:
    """Return an operator machine whose new instance answers as ``ssh`` does."""
    machine = Machine(folder, wire=Deletable())
    machine.rig.ssh = ssh
    return machine


def test_a_first_login_refused_after_running_still_rents(tmp_path: Path) -> None:
    ssh = Refusing(1)
    machine = renting(tmp_path, ssh)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert (ssh.logins, machine.creates()) == (2, 1)
    assert machine.rig.wire.sent("DELETE") == []
    assert f"\n{NOTICE.format(600)}\n" in f"\n{done.stderr}"
    for line in NOTICE.format(600).splitlines():
        assert line not in done.stdout
    assert "Rented instance vast:4242" in done.stdout


def test_a_lasting_refusal_is_cleaned_up_and_says_why(tmp_path: Path) -> None:
    ssh = Refusing(10**6)
    machine = renting(tmp_path, ssh)
    done = machine.run("vast:77", "--yes", readiness_timeout_seconds=1200)
    assert (done.exit_code, done.stdout) == (1, ""), done.stderr
    assert (ssh.logins, machine.creates()) == (61, 1)
    assert len(machine.rig.wire.sent("DELETE")) == 1
    assert f"\n{NOTICE.format(1200)}\n" in f"\n{done.stderr}"
    cause = "ssh said: root@<host>: Permission denied (publickey)."
    assert cause in done.stderr
    assert "@proxy" not in done.stderr
    assert str(tmp_path / "key") not in done.stderr
