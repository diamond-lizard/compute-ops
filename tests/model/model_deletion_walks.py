#!/usr/bin/env python3
# Walk fixed deletion and restoration sequences, with make check-model.
"""Consent, tries and retirement, each reached by a known sequence."""

from typing import TYPE_CHECKING

from model_walk_support import cleaned, walking

if TYPE_CHECKING:
    from pathlib import Path

    from model_machine import Lifecycle

KEY = ("volume", "101")


def _owned(machine: Lifecycle, kind: str) -> None:
    machine.outside(kind=kind)
    machine.adopt(pick=0)
    machine.safe()


def _destroy(machine: Lifecycle, fault: str = "", *, advance: bool = False) -> None:
    machine.destroy(pick=0, fault=fault, advance=advance)
    machine.safe()


def _restored(machine: Lifecycle) -> None:
    machine.backup()
    machine.restore(pick=0)
    machine.safe()
    assert "restored" in machine.site.seen


def _resumed(machine: Lifecycle) -> None:
    machine.resume_deletes(fault="")
    machine.safe()


def test_an_interrupted_delete_is_resumed_with_what_is_left(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        _owned(machine, "instance")
        _destroy(machine, "before")
        _resumed(machine)
        assert len(machine.site.world.sends) == 2
        assert "resume sent" in machine.site.seen
        assert not machine.site.world.live


def test_a_spent_budget_needs_a_new_confirmation(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        _owned(machine, "volume")
        _destroy(machine, "stuck", advance=True)
        _resumed(machine)
        assert len(machine.site.world.sends) == 3
        _destroy(machine)
        assert len(machine.site.world.sends) == 4
        assert not machine.site.world.live


def test_restore_retires_an_explicit_consent(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        _owned(machine, "volume")
        _destroy(machine, "before")
        _restored(machine)
        _resumed(machine)
        _destroy(machine, advance=True)
        assert len(machine.site.world.sends) == 1
        _destroy(machine)
        assert machine.site.world.sends[-1] == ("destroy", KEY)
        assert len(machine.site.world.sends) == 2
        machine.complete()
        _resumed(machine)
        assert "recovery completed" in machine.site.seen
        assert len(machine.site.world.sends) == 2


def test_restore_retires_a_cleanup_consent(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        cleaned(machine, "plain", "ok", fault="before")
        _restored(machine)
        machine.clean(fault="")
        _resumed(machine)
        machine.replay()
        machine.adopt(pick=0)
        machine.safe()
        machine.complete()
        machine.clean(fault="")
        assert "recovery completed" in machine.site.seen
        assert len(machine.site.world.sends) == 1
