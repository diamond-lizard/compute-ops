#!/usr/bin/env python3
# Check a keep is refused before any write on a bad pin file, and resumes later.
"""Real pin files and state; only one sync of the key directory is made to fail."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import named
from adoption_recovery_support import facts
from adoption_support import FakePort
from destroy_records import pinned_instance
from destroy_support import site
from host_sync_support import HostSync
from returned_adoption_checks import current, keep, kept
from returned_adoption_support import vanished

from compute_ops.core.adoption_observe import observe
from compute_ops.core.adoption_state import read_local
from compute_ops.core.adoption_write import record
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_a_bad_pin_file_is_refused_with_nothing_changed(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    vanished(place, found)
    assert found.slot is not None
    pin = place.bound.root / "active" / "known-hosts" / slot_name(found.slot)
    pin.chmod(0o640)
    before = (facts(place), current(place))
    with pytest.raises(StateError, match="nothing was changed"):
        keep(place, found.target.label)
    assert (facts(place), current(place)) == before


def test_a_failure_after_the_first_write_says_so_and_a_rerun_finishes(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    vanished(place, found)
    bound, label = place.bound, found.target.label
    port = FakePort({(ResourceKind.INSTANCE, "9"): label})
    evidence = observe(port, named(ResourceKind.INSTANCE, "9"))
    local = read_local(bound.root, bound.account, evidence.target, "compute_ops")
    # The key directory is first synced once the earlier record's end is committed.
    sync = HostSync(bound.root, 1)
    with (
        writer(bound.root, sync_directory=sync) as owner,
        pytest.raises(StateError, match="earlier record is already gone"),
    ):
        record(owner, bound.account, (evidence, local), "compute_ops", 30)
    assert sync.events == ["dir"]
    assert current(place) == []
    keep(place, label)
    assert current(place) == kept(label)
