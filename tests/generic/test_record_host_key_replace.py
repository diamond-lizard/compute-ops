#!/usr/bin/env python3
# Check an explicit old and a distinct verified new key replace a recorded key.
"""Never silent: the exact old key, fresh consent, and recovery stays active."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_interrupt import interrupt, sibling
from host_key_scene import OLD, Pin, scene
from host_key_state import recovering, trusts
from record_host_key_support import record, refuses, want

from compute_ops.core.host_key_record_types import Recorded
from compute_ops.core.host_key_recording import resolve_host_key_recording
from compute_ops.providers.vast.host_key_recording import vast_recording

if TYPE_CHECKING:
    from pathlib import Path

NEW = "SHA256:second"


@pytest.mark.parametrize("carried", [False, True])
def test_the_named_old_key_is_replaced_by_the_verified_new_one(
    tmp_path: Path, *, carried: bool
) -> None:
    this, operator = scene(tmp_path, Pin(carried=carried)), Operator()
    done = record(this, operator, want(this, NEW, OLD))
    assert (done.kind, done.replaced, done.restored) == (
        Recorded.REPLACED,
        OLD,
        carried,
    )
    assert trusts(this, NEW)
    assert not trusts(this, OLD)
    assert operator.asked == 1
    assert f"replaces the key {OLD}" in operator.shown.getvalue()


def test_recovery_stays_active_through_a_replacement(tmp_path: Path) -> None:
    this, operator = scene(tmp_path), Operator()
    recovering(this.root, this.account)
    done = record(this, operator, want(this, NEW, OLD))
    assert done.recovery_pending
    assert "Recovery stays active" in operator.shown.getvalue()
    assert trusts(this, NEW)


@pytest.mark.parametrize("replaces", [None, "SHA256:other"])
def test_a_missing_or_wrong_old_key_never_replaces(
    tmp_path: Path, replaces: str | None
) -> None:
    this, operator = scene(tmp_path), Operator()
    refuses(this, "replace it explicitly", operator, want(this, NEW, replaces))
    assert operator.asked == 0


def test_the_same_key_is_not_recorded_again(tmp_path: Path) -> None:
    this = scene(tmp_path, observed=(b"[proxy]:100 ssh-ed25519 first\n",))
    refuses(this, "already recorded", request=want(this, OLD, OLD))


def test_a_declined_replacement_keeps_the_old_key(tmp_path: Path) -> None:
    this = scene(tmp_path)
    refuses(this, "declined", Operator("no"), want(this, NEW, OLD))
    assert trusts(this, OLD)


@pytest.mark.parametrize("after_swap", [False, True])
def test_an_interrupted_replacement_is_resolved_by_the_neutral_resolver(
    tmp_path: Path, *, after_swap: bool
) -> None:
    this = scene(tmp_path)
    interrupt(this, after_swap=after_swap)
    assert not trusts(this, NEW)
    recording = vast_recording(this.access, Operator().confirmation())
    done = resolve_host_key_recording(recording, this.held.identity)
    assert done.fingerprint == (NEW if after_swap else OLD)
    assert trusts(this, NEW) is after_swap
    assert trusts(this, OLD) is not after_swap
    assert sibling(this).exists() is False
