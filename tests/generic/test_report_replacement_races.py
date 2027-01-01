#!/usr/bin/env python3
# Race a whole report against a replacement or a finished delete, with make pytest.
"""A change during a listing refuses the report instead of raising a false alert."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

import pytest
from common_report_support import report_of
from installation_support import restore_copy
from report_inventory_rows import batch, inst
from report_inventory_support import Script
from resource_fixtures import adopted, destroyed, live
from simulated_installation import simulated_install
from state_fixtures import bind
from state_support import ACCOUNT

from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

CHANGED = "Installation or local evidence changed"


def restored(root: Path) -> object:
    """Publish a recovery copy of the current installation for the same account."""
    return restore_copy(root, local_evidence(root).observed)


def switched(root: Path) -> object:
    """Put an installation of another account, without records, in its place."""
    return simulated_install(root, replace(ACCOUNT, account_id="other"), b"second")


def listing(during: Callable[[], object] | None = None, *ids: str) -> Script:
    """Script the recorded account showing these instances and no volumes."""
    rows = batch(*(inst("vast", native) for native in ids))
    return Script("vast", ACCOUNT, rows, batch(), during)


@pytest.mark.parametrize(
    ("replacement", "later"),
    [
        (restored, ["access", "instances", "volumes"]),
        (switched, ["access"]),
    ],
)
def test_a_replacement_during_a_listing_refuses_the_report(
    tmp_path: Path,
    replacement: Callable[[Path], object],
    later: list[str],
) -> None:
    bound = bind(tmp_path)
    root = bound.root
    adopted(bound, "9", ResourceKind.INSTANCE)
    first = local_evidence(root).observed
    racing = listing(partial(replacement, root), "9")
    with pytest.raises(StateError, match=CHANGED):
        report_of(root, racing)
    assert racing.calls == ["access", "instances", "volumes"]
    assert local_evidence(root).observed.installation_id != first.installation_id
    fresh = listing(None, "9")
    report_of(root, fresh)
    assert fresh.calls == later


@pytest.mark.parametrize("kind", [ResourceKind.INSTANCE, ResourceKind.VOLUME])
def test_a_delete_finished_during_a_listing_is_not_reported_as_a_disappearance(
    tmp_path: Path, kind: ResourceKind
) -> None:
    bound = bind(tmp_path)
    root = bound.root
    item = adopted(bound, "9", kind)
    racing = listing(lambda: destroyed(bound, live(item)))
    with pytest.raises(StateError, match=CHANGED):
        report_of(root, racing)
    assert racing.calls == ["access", "instances", "volumes"]
    found = report_of(root, listing())
    assert (found.issues, found.resources) == ((), ())
