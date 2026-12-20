#!/usr/bin/env python3
# Exercise observation of pending and completed readiness.
"""Readiness and its pin must be reported consistently during startup."""

from typing import TYPE_CHECKING

from deletion_support import LIVE
from installation_support import install
from observation_support import advance

from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from pathlib import Path


def test_pending_pin_is_not_settled_readiness(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        key = advance(owner, "ssh")
        facts = observe(tmp_path, (1,))
        (pin,) = facts.records
        assert pin.pending is not None
        assert pin.recorded is None
        (item,) = facts.operations
        assert item.work.outcome.op_id == key
        assert item.work.startup is not None
        assert item.work.startup.instance == LIVE.identity
        assert not item.work.startup.ready
        assert pin.pending.request.attempt_id == item.work.startup.attempt_id


def test_durable_success_wins_even_before_lock_closes(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        advance(owner, "successful")
        facts = observe(tmp_path, (1,))
        (item,) = facts.operations
        assert item.liveness is Liveness.TERMINAL
        assert item.work.outcome.disposition == "successful"
        assert item.work.startup is not None
        assert item.work.startup.ready
        assert facts.records[0].recorded is not None
        assert facts.records[0].pending is None
