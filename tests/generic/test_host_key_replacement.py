#!/usr/bin/env python3
# Replace a recorded host key and prove exactly which key is trusted afterwards.
"""Local trust is judged by the record and the slot file, never by a connection."""

import stat
from typing import TYPE_CHECKING

from checked_support import ACCOUNT
from host_key_approval import Approval
from host_key_fakes import FREE, OWNED
from host_key_scene import NEW, OLD, Pin, line, scene
from host_key_state import recovering, trusts
from pin_support import slot_file
from state_support import ACCOUNT as OWNER

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinFile, PinSource
from compute_ops.core.state.pin_standing import PinUse, pin_standing
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.vast.host_key_replacement import replace_host_key
from compute_ops.providers.vast.host_key_types import HostKeyOutcome

if TYPE_CHECKING:
    from pathlib import Path


def test_an_ordinary_pin_is_replaced_by_exactly_the_approved_key(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    approval = Approval()
    outcome = replace_host_key(this.access, this.request(), approval.confirmation())
    assert outcome == HostKeyOutcome("proxy:100", OLD, NEW, restored=False)
    assert trusts(this, NEW)
    assert not trusts(this, OLD)
    path = slot_file(this.root)
    assert path.read_bytes() == line("second")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert not path.with_name(path.name + ".replace").exists()
    shown = approval.shown.getvalue()
    for part in (OLD, NEW, "proxy:100", "instance 9", "this installation"):
        assert part in shown
    assert len(approval.prompts) == 1
    assert "recovery" not in shown
    assert this.observer.calls == [("proxy", 100)] * 2
    assert this.verifier.clients == [this.access.client] * 2
    assert len(this.transport.requests) == 2
    # Free before the answer; only the writer, never the guard, after it.
    for probes in (this.transport.probes, this.verifier.probes, this.observer.probes):
        assert probes == [FREE, OWNED]


def test_the_replacement_is_recorded_as_independent_by_this_installation(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    replace_host_key(this.access, this.request(), Approval().confirmation())
    with installation(this.root) as tree, snapshot(tree) as db:
        saved = host_key(db, this.target.slot)
        assert saved is not None
        assert saved.source is PinSource.INDEPENDENT
        assert saved.issued.installation_id == stamp(db).installation_id
        assert pending_pin(db, this.target.slot) is None


def test_a_restored_pin_is_replaced_and_becomes_ordinary(tmp_path: Path) -> None:
    this = scene(tmp_path, Pin(carried=True))
    approval = Approval()
    outcome = replace_host_key(this.access, this.request(), approval.confirmation())
    assert outcome.restored
    assert "restored installation" in approval.shown.getvalue()
    assert trusts(this, NEW)
    assert not trusts(this, OLD)
    seen = PinFile(this.target, NEW)
    with installation(this.root) as tree, snapshot(tree) as db:
        assert pin_standing(db, ACCOUNT, this.target, seen).use is PinUse.ORDINARY


def test_during_a_recovery_the_replacement_is_audited_and_the_gate_stays(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path, Pin(account=OWNER))
    recovering(this.root)
    approval = Approval()
    replace_host_key(this.access, this.request(), approval.confirmation())
    shown = approval.shown.getvalue()
    assert "restoration recovery is active" in shown
    assert "does not complete the recovery" in shown
    assert trusts(this, NEW)
    assert not trusts(this, OLD)
    with installation(this.root) as tree, snapshot(tree) as db:
        actions = [
            row[0] for row in db.execute("SELECT action FROM restoration_action")
        ]
        assert pending_recovery(db) is not None
    assert actions.count("pin") == 2
