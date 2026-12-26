#!/usr/bin/env python3
# Check an acknowledged never shown instance while a restoration recovery waits.
"""Real restored state; the answer and the provider are scripted."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, LIVE
from destroy_answers import EMPTY, GONE
from destroy_ledger import recorded
from destroy_recovery_support import asked, restore
from destroy_resume_support import KindPort
from key_sight_support import previewed
from port_support import at
from recovery_execution_support import actions
from sighting_support import seen_ids, unseen
from unseen_deleted_support import NEVER, unconfirmed

from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_it_is_settled_only_by_an_answered_question(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    place = unconfirmed(tmp_path)
    restore(place)
    question = previewed(place.access, GONE, EMPTY)
    port = KindPort([ABSENT])
    with pytest.raises(StateError, match="advance consent"):
        destroy(port, place.access, at(), question, place.plan())
    assert unseen(place.access.root) == ["9"]
    capsys.readouterr()
    assert destroy(port, place.access, at(), question, asked(place)) is True
    assert (port.sends, recorded(place)) == ([], ())
    assert "outcome" in actions(place.bound.root)
    assert capsys.readouterr().err.count(f"{NEVER}9") == 1


def test_a_sighting_is_audited(tmp_path: Path) -> None:
    place = unconfirmed(tmp_path)
    restore(place)
    question = previewed(place.access, GONE, EMPTY)
    port = KindPort([LIVE])
    with pytest.raises(StateError, match="which it had never shown"):
        destroy(port, place.access, at(), question, asked(place))
    assert (port.sends, seen_ids(place.access.root)) == ([], ["9"])
    assert actions(place.bound.root) == ["outcome"]
