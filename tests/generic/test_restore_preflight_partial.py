#!/usr/bin/env python3
# Keep known blockers beside independent read failures in real state.
"""Damage is one logical row of a disposable database, never production code."""

from typing import TYPE_CHECKING

from attempt_support import POLICY, VOLUME
from rental_fixtures import running
from restore_preflight_support import active_database, damage, fresh_unclear
from state_fixtures import bind
from state_support import ACCOUNT

from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.recovery.preflight_outgoing import capture_outgoing
from compute_ops.core.recovery.preflight_unreadable_types import UnreadableCreate
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

KNOWN = ((ACCOUNT.provider, ACCOUNT.account_id),)


def test_unreadable_fresh_attempt_blocks_its_instance_create(tmp_path: Path) -> None:
    with fresh_unclear(tmp_path) as (execution, volume):
        sent = execution.attempt
        sql = "DELETE FROM volume_terms WHERE attempt_id = ?"
        damage(active_database(tmp_path / "state"), sql, volume.attempt_id)
        seen = capture_outgoing(execution.owner).exposure
    assert seen.creates == ()
    (blocker,) = seen.unreadable_creates
    assert (blocker.attempt_id, blocker.status, blocker.usable) == (
        sent.attempt_id,
        AttemptStatus.UNCLEAR,
        True,
    )
    assert {(g.section, g.reason, g.subject) for g in seen.gaps} == {
        (GapSection.ATTEMPT, GapReason.INVALID, sent.attempt_id),
        (GapSection.TERMS, GapReason.INVALID, volume.attempt_id),
    }


def test_unreadable_attempt_stays_a_typed_blocker(tmp_path: Path) -> None:
    with fresh_unclear(tmp_path) as (execution, _volume):
        sent = execution.attempt
        sql = "DELETE FROM instance_terms WHERE attempt_id = ?"
        damage(active_database(tmp_path / "state"), sql, sent.attempt_id)
        seen = capture_outgoing(execution.owner).exposure
    assert seen.creates == ()
    assert seen.unreadable_creates == (
        UnreadableCreate(
            attempt_id=sent.attempt_id,
            provider=ACCOUNT.provider,
            kind=ResourceKind.INSTANCE,
            label=sent.label,
            status=AttemptStatus.UNCLEAR,
            reason=GapReason.INVALID,
            usable=False,
        ),
    )
    assert [(g.section, g.subject) for g in seen.gaps] == [
        (GapSection.ATTEMPT, sent.attempt_id)
    ]
    assert [c.quote for c in seen.charges] == [VOLUME]


def test_missing_primary_binding_keeps_the_unresolved_attempt(tmp_path: Path) -> None:
    with running(bind(tmp_path), POLICY) as execution:
        damage(
            active_database(tmp_path / "state"),
            "DELETE FROM binding",
            trigger="retain_binding",
        )
        seen = capture_outgoing(execution.owner).exposure
    sent = execution.attempt
    assert seen.stamp is None
    (blocker,) = seen.unreadable_creates
    assert (blocker.attempt_id, blocker.label) == (sent.attempt_id, sent.label)
    assert blocker.status is AttemptStatus.UNCONFIRMED
    assert GapSection.INSTALLATION in {g.section for g in seen.gaps}
