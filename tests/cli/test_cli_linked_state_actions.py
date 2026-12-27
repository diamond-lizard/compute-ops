#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_actions.py
"""A resource command keeps its state when the link changes during a question."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY, desk, sent
from cli_resource_action_key_support import KEY, Tools, pinning
from cli_resource_action_support import Desk
from destroy_answers import DELETED, EMPTY, LIVE
from destroy_ledger import recorded
from destroy_records import instance
from destroy_support import site
from fake_transport import ScriptedTransport
from link_support import linked, retargeting
from pin_support import slot_file
from record_host_key_fixtures import bare
from settle_attempt_support import pending, status
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import record_command
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path


def _moved_while_asked(at: Desk, folder: Path, real: Path) -> Path:
    """Reach ``real`` through a link which leads elsewhere once asked."""
    empty = folder / "empty"
    empty.mkdir(mode=0o700)
    at.root = linked(folder / "link", real)
    at.during = retargeting(at.root, empty)
    return empty


def test_forget_keeps_its_state(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    at = desk(place, tmp_path, EMPTY, EMPTY)
    at.replies = ["yes"]
    empty = _moved_while_asked(at, tmp_path, place.access.root)
    done = at.invoke(forget_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    assert recorded(place) == ()
    assert list(empty.iterdir()) == []


def test_releasing_an_attempt_keeps_its_state(tmp_path: Path) -> None:
    (tmp_path / "s").mkdir()
    bound, attempt = pending(tmp_path / "s")
    wire = ScriptedTransport([EMPTY, EMPTY, EMPTY, EMPTY])
    at = Desk(tmp_path, bound.root, wire, ACCOUNT, ["yes"])
    empty = _moved_while_asked(at, tmp_path, bound.root)
    done = at.invoke(forget_command, "--rental-attempt", attempt.attempt_id)
    assert done.exit_code == 0, done.stderr
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED
    assert list(empty.iterdir()) == []


def test_destroy_keeps_its_state(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    at = desk(place, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    at.replies = ["yes"]
    empty = _moved_while_asked(at, tmp_path, place.access.root)
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 0, done.stderr
    assert sent(at) == ["/api/v0/instances/9/"]
    assert recorded(place) == ()
    assert list(empty.iterdir()) == []


def test_recording_a_host_key_keeps_its_state(tmp_path: Path) -> None:
    this = bare(tmp_path)
    real = this.root
    at = pinning(this, tmp_path, Tools("ed25519"), KEY, "", "yes")
    empty = _moved_while_asked(at, tmp_path, real)
    done = at.invoke(record_command, "vast:9")
    assert done.exit_code == 0, done.stderr
    assert slot_file(real).exists()
    assert list(empty.iterdir()) == []
