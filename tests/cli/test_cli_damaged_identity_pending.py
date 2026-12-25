#!/usr/bin/env python3
# Check a pending deletion over a record damaged after it was authorised.
"""Real commands and state; only the wire, the owner and ssh are fakes."""

from typing import TYPE_CHECKING

from cli_damaged_identity_support import MISFIT, RENAMED, said_of
from cli_damaged_records_support import damaged, refusal
from cli_rent_support import Machine
from cli_rent_wire import RentWire
from cli_resource_action_destroy_support import DESTROY
from cli_resource_action_support import Desk
from destroy_ledger import try_replies
from destroy_support import Naps, Site
from destroy_transports import Crashing
from fake_transport import ok
from vast_rental_wire_support import NEW, answer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

PRESENT = ok(f'{{"instances": {{"id": {NEW}}}}}')


class Deleting(RentWire):
    """A rental wire which also acknowledges a delete and stops listing."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer a delete here and every other route as a rental."""
        if request.method != "DELETE":
            return super().send(request)
        self.requests.append(request)
        self.record = None
        return answer({"success": True})


def _pending(folder: Path) -> Machine:
    """Rent, cut a destruction short as it sends, then damage the record."""
    machine = Machine(folder, wire=Deleting())
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    root, proof = machine.rig.access.root, machine.rig.owner.account
    at = Desk(folder, root, Crashing([PRESENT, PRESENT]), proof)
    cut = at.invoke(DESTROY, f"vast:{NEW}", "--yes")
    assert isinstance(cut.exception, RuntimeError), cut.stderr
    damaged(root, RENAMED.replace("'8'", "'1'"))
    return machine


def test_destroy_instance_refuses_a_pending_deletion(tmp_path: Path) -> None:
    machine = _pending(tmp_path)
    root, proof = machine.rig.access.root, machine.rig.owner.account
    at = Desk(tmp_path, root, Crashing([]), proof, ["yes"])
    said = refusal(at, DESTROY, f"vast:{NEW}")
    assert said_of(str(NEW)) in said
    assert at.prompts == []


def test_a_resumed_deletion_stops_the_rental_plainly(tmp_path: Path) -> None:
    machine = _pending(tmp_path)
    place = Site(machine.rig.access, machine.rig.bound, Naps())
    creates = machine.creates()
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert isinstance(done.exception, SystemExit)
    assert said_of(str(NEW)) in done.stderr
    assert MISFIT in done.stderr
    billing = "Resources recorded here may still exist and be billing"
    assert f"{billing}; check the Vast console." in done.stderr
    assert "State database operation failed" not in done.stderr
    assert machine.creates() == creates
    # The delete was authorised before the damage, so it is still sent.
    assert len(machine.wire.sent("DELETE")) == 1
    assert try_replies(place) == ("interrupted", "deleted")
