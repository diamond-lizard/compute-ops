#!/usr/bin/env python3
# Hold the writer, never the guard, once the answer is given, and keep the mode shown.
"""A writer taken meanwhile or a recovery that moved refuses and changes nothing."""

from contextlib import ExitStack
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from host_key_approval import Approval
from host_key_scene import NEW, OLD, Pin, line, scene
from host_key_state import frozen, recovering, trusts
from state_support import ACCOUNT as OWNER

from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.pin_preview import Replacement, preview_replacement
from compute_ops.core.state.pin_replacing import replace_key
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.host_key_replacement import replace_host_key

if TYPE_CHECKING:
    from pathlib import Path


def test_a_writer_taken_during_the_answer_refuses_before_any_new_provider_call(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    before = frozen(this)
    stack = ExitStack()

    def occupy() -> None:
        stack.enter_context(writer(this.root))

    approval = Approval(during=occupy)
    with stack, pytest.raises(WriterBusyError):
        replace_host_key(this.access, this.request(), approval.confirmation())
    assert frozen(this) == before
    assert trusts(this, OLD)
    assert len(this.transport.requests) == 1
    assert len(this.verifier.clients) == 1
    assert len(this.observer.calls) == 1


def test_a_recovery_started_during_the_answer_is_refused_and_kept(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path, Pin(account=OWNER))
    seen = []

    def restore() -> None:
        recovering(this.root)
        seen.append(frozen(this))

    approval = Approval(during=restore)
    with pytest.raises(StateError, match="changed since it was shown"):
        replace_host_key(this.access, this.request(), approval.confirmation())
    assert frozen(this) == seen[0]
    assert trusts(this, OLD)
    assert not trusts(this, NEW)


@pytest.mark.parametrize("active", [False, True])
def test_a_recovery_mode_other_than_the_one_shown_is_refused(
    tmp_path: Path, *, active: bool
) -> None:
    this = scene(tmp_path, Pin(account=OWNER))
    if active:
        recovering(this.root)
    access = this.access
    shown = preview_replacement(
        this.root, this.account, this.held.identity, this.target.endpoint, access.reader
    )
    assert shown.recovering is active
    plan = Replacement(replace(shown, recovering=not active), NEW, line("second"))
    before = frozen(this)
    with (
        writer(this.root) as owner,
        pytest.raises(StateError, match="recovery state changed"),
    ):
        replace_key(owner, this.account, plan, access.reader, access.clock)
    assert frozen(this) == before
