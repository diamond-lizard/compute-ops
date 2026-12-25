#!/usr/bin/env python3
# Refuse unsafe roots, inputs and blockers before any prompt.
"""Nothing is asked, nothing is read from a provider and nothing changes."""

from typing import TYPE_CHECKING
from uuid import uuid4

from publication_support import storage
from restore_install_scenes import plain
from restore_install_script import Accounts, Script
from restore_install_support import Setup, run
from restore_preflight_support import fresh_unclear
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.recovery.preflight_step_types import Step, StepKind
from compute_ops.core.state.locks import writer
from compute_ops.core.state.terms import InstanceTerms

if TYPE_CHECKING:
    from pathlib import Path


def _refused(tmp_path: Path, setup: Setup | None = None) -> tuple[Refused, Script]:
    fx = consistent(tmp_path)
    script = Script(tmp_path / "state")
    result = run(tmp_path, fx, script, setup)
    assert isinstance(result, Refused)
    return result, script


def test_unresolved_create_blocks_with_label_rates_and_next_step(
    tmp_path: Path,
) -> None:
    with fresh_unclear(tmp_path) as (execution, _):
        sent = execution.attempt
    accounts = Accounts()
    result, script = _refused(tmp_path, Setup(accounts=accounts))
    assert result.kind is RefusalKind.BLOCKED
    assert (script.asked, accounts.calls) == ([], [])
    assert result.preview is not None
    shown = result.preview.base
    assert sent.label in {c.old.attempt.label for c in shown.comparison.lost_creates}
    terms = sent.quote.terms
    assert isinstance(terms, InstanceTerms)
    assert any(
        (c.label, c.item, c.unit, c.amount)
        == (sent.label, "compute", "hour", terms.hourly_rate)
        for c in shown.charges
    )
    assert Step(kind=StepKind.SETTLE_ATTEMPT, argument=sent.attempt_id) in shown.steps


def test_busy_writer_is_a_hard_refusal(tmp_path: Path) -> None:
    plain(tmp_path)
    with writer(tmp_path / "state"):
        result, script = _refused(tmp_path)
    assert result.kind is RefusalKind.BUSY
    assert script.asked == []


def test_interrupted_publication_is_a_hard_refusal(tmp_path: Path) -> None:
    plain(tmp_path)
    (tmp_path / "state" / f"stage-{uuid4().hex}").mkdir(mode=0o700)
    result, script = _refused(tmp_path)
    assert "Interrupted publication" in result.reason
    assert script.asked == []


def test_root_outside_every_durable_anchor_is_refused_naming_the_root(
    tmp_path: Path,
) -> None:
    other = tmp_path / "other"
    other.mkdir()
    result, script = _refused(tmp_path, Setup(media=storage(other)))
    assert result.kind is RefusalKind.UNSAFE_ROOT
    assert result.path == tmp_path / "state"
    assert script.asked == []
