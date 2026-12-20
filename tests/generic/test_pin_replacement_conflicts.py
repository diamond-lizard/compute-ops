#!/usr/bin/env python3
# Exercise stale and conflicting host key replacements.
"""An invalid replacement must preserve the latest valid write."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from startup_support import startup
from state_support import ACCOUNT, SECOND, observed

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.pin_evidence import PinFile, PinRequest
from compute_ops.core.state.pin_settlement import abandon_replacement, settle_pin
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.pins import pending_pin, usable_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_conflicts_and_stale_intents_preserve_the_new_write(tmp_path: Path) -> None:
    run = startup(tmp_path)
    with pytest.raises(StateError, match="independent"), run.write() as db:
        abandon_replacement(db, ACCOUNT, run.pending, PinFile(run.target, None))
    run.ssh()
    original = run.pin()
    changed = replace(run.target, endpoint="other.invalid:22")
    request = PinRequest(changed, expected_fingerprint="verified")
    with run.write() as db:
        old = begin_pin(db, ACCOUNT, request, original, 9)
    with run.write() as db:
        abandon_replacement(db, ACCOUNT, old, original)
    with run.write() as db:
        current = begin_pin(db, ACCOUNT, request, original, 10)
    before = observed(run.path)
    for wrong in (
        replace(original, fingerprint=None),
        replace(original, fingerprint="unrecognized"),
        replace(original, target=replace(run.target, slot=run.target.slot + 1)),
        PinFile(changed, "verified"),
    ):
        with pytest.raises(StateError, match="unchanged"), run.write() as db:
            abandon_replacement(db, ACCOUNT, current, wrong)
    with pytest.raises(StateError, match="stale"), run.write() as db:
        abandon_replacement(db, ACCOUNT, old, original)
    with pytest.raises(StateError, match="provider"), run.write() as db:
        abandon_replacement(db, SECOND, current, original)
    assert observed(run.path) == before
    file = PinFile(changed, "verified")
    with run.write() as db:
        assert pending_pin(db, changed.slot) == current
        settle_pin(db, ACCOUNT, current, file, 11)
    with snapshot(run.path) as db:
        assert usable_pin(db, ACCOUNT, changed, file)
