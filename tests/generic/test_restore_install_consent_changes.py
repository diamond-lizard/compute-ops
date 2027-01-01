#!/usr/bin/env python3
# Change what can be inspected, or add an attempt, while consent is being asked.
"""Real file moves and real rentals; the scripted hook runs with no writer held."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, POLICY
from installation_support import install
from rental_fixtures import running
from restore_install_script import Script
from restore_install_support import ident, run
from restore_stage_fixtures import consistent
from state_fixtures import bind

from compute_ops.core.recovery.install_kinds import Decision, Difference
from compute_ops.core.recovery.install_results import Changed
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import MARKER

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.rental import Rental


def test_inspection_which_fails_during_consent_is_reported_as_a_change(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    first = install(root)
    database = root / "active" / DATABASE
    script = Script(root, hooks={Decision.RESTORE: database.unlink})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.OUTGOING
    assert script.asked == [Decision.RESTORE]
    assert not database.exists()
    marker = (root / "active" / MARKER).read_text()
    assert marker.split()[-1] == first.installation_id
    assert list(root.glob("stage-*")) == []


def test_inspection_which_recovers_during_consent_is_reported_as_a_change(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    first = install(root)
    database, aside = root / "active" / DATABASE, tmp_path / "aside.db"
    database.rename(aside)

    def back() -> None:
        aside.rename(database)

    script = Script(root, hooks={Decision.UNCERTAINTY: back})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.OUTGOING
    assert script.asked == [Decision.UNCERTAINTY, Decision.RESTORE]
    assert ident(root) == first.installation_id
    assert list(root.glob("stage-*")) == []


@pytest.mark.parametrize("policy", [POLICY, FRESH], ids=["instance", "volume"])
def test_an_attempt_made_during_consent_blocks_and_is_named(
    tmp_path: Path, policy: Rental
) -> None:
    fx = consistent(tmp_path)
    bound = bind(tmp_path)
    sent: list[str] = []

    def rent() -> None:
        with running(bound, policy) as execution:
            sent.append(execution.attempt.label)
            execution.unclear()

    script = Script(bound.root, hooks={Decision.RESTORE: rent})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.BLOCKER
    assert result.comparison is not None
    lost = [c.old.attempt.label for c in result.comparison.lost_creates]
    assert lost == sent
    assert ident(bound.root) == bound.first.installation_id
    assert list(bound.root.glob("stage-*")) == []
