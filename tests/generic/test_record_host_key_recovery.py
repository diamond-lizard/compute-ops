#!/usr/bin/env python3
# Check a first key is recorded during recovery on a fresh answer, gate untouched.
"""Restored-unpinned and adopted instances; an injected asker is enough there."""

import io
from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_state import frozen, recovering, trusts
from record_host_key_fixtures import bare
from record_host_key_support import readiness_of, record, want

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.host_key_record_types import Recorded
from compute_ops.core.record_host_key import record_host_key
from compute_ops.core.recovery_permissions import recovery_pending
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.host_key_recording import vast_recording

if TYPE_CHECKING:
    from pathlib import Path

KEY = "SHA256:first"


@pytest.mark.parametrize("adopt", [False, True])
def test_a_first_key_is_recorded_during_recovery_and_the_gate_stays(
    tmp_path: Path, *, adopt: bool
) -> None:
    this, operator = bare(tmp_path, adopt=adopt), Operator()
    recovering(this.root, this.account)
    before = readiness_of(this)
    done = record(this, operator)
    assert (done.kind, done.recovery_pending) == (Recorded.FIRST, True)
    assert recovery_pending(this.root)
    assert readiness_of(this) == before
    assert trusts(this, KEY)
    assert operator.asked == 1
    assert "Recovery stays active" in operator.shown.getvalue()


def test_an_injected_asker_without_a_terminal_suffices_during_recovery(
    tmp_path: Path,
) -> None:
    this, operator = bare(tmp_path), Operator()
    recovering(this.root, this.account)
    ask = operator.confirmation(terminal=False)
    done = record_host_key(vast_recording(this.access, ask), want(this))
    assert done.kind is Recorded.FIRST
    assert trusts(this, KEY)


def test_advance_consent_during_recovery_is_refused_before_anything_is_read(
    tmp_path: Path,
) -> None:
    this, out = bare(tmp_path), io.StringIO()
    recovering(this.root, this.account)
    before = frozen(this)
    ask = Confirmation(given_in_advance=True, output=out, input_stream=io.StringIO())
    with pytest.raises(StateError, match="interactive answer"):
        record_host_key(vast_recording(this.access, ask), want(this))
    assert (this.verifier.clients, this.observer.calls, out.getvalue()) == ([], [], "")
    assert frozen(this) == before
    assert recovery_pending(this.root)
