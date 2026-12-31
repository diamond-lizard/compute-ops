#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_adoption_named_volume.py
"""After a restore, only the volume a create reply named can settle its attempt."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, run, unresolved
from adoption_recovery_support import restored_unresolved
from adoption_support import LABEL, FakePort
from destroy_recovery_support import restore
from destroy_support import site
from operation_support import update

from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.locks import writer
from compute_ops.core.state.retention_match import CONFLICT
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.volume_findings import store_named_id
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.state.attempts import Attempt

DISK = ResourceKind.VOLUME


def restored_named(parent: Path, native: str) -> tuple[Site, Attempt]:
    """Restore an unclear volume attempt whose create reply named this ID."""
    place = site(parent)
    attempt = unresolved(place, DISK)
    with writer(place.bound.root) as owner, update(owner) as db:
        store_named_id(db, attempt.attempt_id, native)
    restore(place)
    return place, attempt


def test_the_named_volume_with_the_attempts_label_settles_it(tmp_path: Path) -> None:
    place, attempt = restored_named(tmp_path, "11")
    port = FakePort({(DISK, "11"): attempt.label})
    done = run(place, port, named(DISK, "11"), Operator().confirmation())
    assert done.disposition is Disposition.RESTORED_ATTEMPT
    assert done.resource.target.identity.native_id == "11"
    assert attempt.label == done.resource.target.label


def test_another_volume_with_the_attempts_label_is_refused(tmp_path: Path) -> None:
    place, attempt = restored_named(tmp_path, "11")
    port = FakePort({(DISK, "12"): attempt.label})
    operator = Operator()
    with pytest.raises(StateError, match=CONFLICT):
        run(place, port, named(DISK, "12"), operator.confirmation())
    assert operator.asked == 0


def test_the_named_volume_under_another_label_is_refused(tmp_path: Path) -> None:
    place, _ = restored_named(tmp_path, "11")
    port = FakePort({(DISK, "11"): LABEL})
    operator = Operator()
    with pytest.raises(StateError, match=CONFLICT):
        run(place, port, named(DISK, "11"), operator.confirmation())
    assert operator.asked == 0


def test_a_volume_attempt_without_a_named_id_still_takes_its_label(
    tmp_path: Path,
) -> None:
    place, attempt = restored_unresolved(tmp_path, DISK)
    port = FakePort({(DISK, "12"): attempt.label})
    done = run(place, port, named(DISK, "12"), Operator().confirmation())
    assert done.disposition is Disposition.RESTORED_ATTEMPT
