#!/usr/bin/env python3
# Check the ordered resource inventory, including equal IDs of different kinds.
"""Provider, kind and native ID together identify one recorded resource."""

from typing import TYPE_CHECKING

from attempt_support import FRESH, POLICY
from deletion_support import LIVE, empty_ledger
from startup_support import startup
from state_support import ACCOUNT, SECOND, observed

from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.resources import Observation, Target, recorded
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_empty_installation_has_no_resources(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with snapshot(ledger.path) as db:
        assert recorded_all(db) == ()


def test_inventory_orders_by_kind_then_id_and_keeps_equal_ids_apart(
    tmp_path: Path,
) -> None:
    run = startup(tmp_path, FRESH)
    for number, native in enumerate(("0009", "0001")):
        identity = ResourceId(ACCOUNT.provider, native)
        label = POLICY.prefix + "_" + "ab"[number] * 32
        target = Target(identity, ResourceKind.VOLUME, label)
        with run.write() as db:
            adopt_manual(db, ACCOUNT, Observation(target, 8 + number), POLICY.prefix)
    with snapshot(run.path) as db:
        found = recorded_all(db)
        keys = [(r.target.kind.value, r.target.identity.native_id) for r in found]
        assert keys == [
            ("instance", "0009"),
            ("volume", "0001"),
            ("volume", "0009"),
            ("volume", "0011"),
        ]
        for item in found:
            key = (item.target.identity, item.target.kind)
            assert recorded(db, *key) == item
        assert recorded(db, LIVE.identity, ResourceKind.INSTANCE) == found[0]


def test_inventory_orders_providers_first(tmp_path: Path) -> None:
    run = startup(tmp_path)
    label = POLICY.prefix + "_" + "c" * 32
    other = Target(ResourceId(SECOND.provider, "0009"), ResourceKind.VOLUME, label)
    with change(run.path, run.owner, observed(run.path), SECOND) as db:
        adopt_manual(db, SECOND, Observation(other, 9), POLICY.prefix)
    with snapshot(run.path) as db:
        found = recorded_all(db)
    keys = [(r.target.identity.provider, r.target.kind.value) for r in found]
    assert keys == [(SECOND.provider, "volume"), (ACCOUNT.provider, "instance")]
