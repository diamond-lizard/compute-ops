#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_ownership_success.py
"""The proven personal account reaches each command, whichever key it uses."""

from functools import partial
from typing import TYPE_CHECKING

from cli_ownership_support import desk
from destroy_answers import DELETED, EMPTY, LIVE
from destroy_ledger import recorded
from destroy_records import instance
from destroy_support import site_from_bound
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from ownership_wire import Owned, verifier
from state_fixtures import bind
from vast_adoption_support import later_page

from compute_ops.cli.resource_action import destroy_command
from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from pathlib import Path

DESTROY = partial(destroy_command, "instance")


def test_state_bound_with_one_key_accepts_a_rotated_key(tmp_path: Path) -> None:
    first = Owned(ScriptedTransport([]), key_id=7)
    parent = tmp_path / "site"
    parent.mkdir()
    proven = partial(verifier(), scripted_client(first, "first-key"))
    place = site_from_bound(bind(parent, proven))
    instance(place)
    at, wire = desk(tmp_path, place.access.root, LIVE, LIVE, DELETED, EMPTY)
    wire.key_id = 8
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, done.stderr
    assert "Destroyed instance vast:9." in done.stdout
    assert [sent.method for sent in wire.others] == ["GET", "GET", "DELETE", "GET"]
    assert recorded(place) == ()


def test_a_recorded_instance_that_vanished_is_forgotten(tmp_path: Path) -> None:
    parent = tmp_path / "site"
    parent.mkdir()
    owned = Owned(ScriptedTransport([]))
    place = site_from_bound(bind(parent, partial(verifier(), scripted_client(owned))))
    instance(place)
    at, _ = desk(tmp_path, place.access.root, EMPTY, EMPTY)
    at.replies = ["yes"]
    done = at.invoke(forget_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    assert recorded(place) == ()


def test_a_first_adoption_binds_the_proven_account_after_the_answer(
    tmp_path: Path,
) -> None:
    root = tmp_path / "fresh"
    at, _ = desk(tmp_path, root, *(ok(text) for text in later_page() * 2))
    at.replies = ["yes", "yes"]
    done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    assert "tied to\n  Vast account ID 42; it will not include" in done.stderr
    assert "Recorded instance vast:9 (manual)." in done.stdout
