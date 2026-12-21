#!/usr/bin/env python3
# Check which resources an explicit charge request reads, once, in one window.
"""Only verified, owned, recorded resources are read, once each, in one window."""

from typing import TYPE_CHECKING

from common_report_support import OURS, seen, volume
from report_billing_ledgers import INSTANCE, WINDOW, Ledgers, with_ledger
from report_billing_support import adopt_second, explicit, listing, states
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT, SECOND

from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

VOLUME = ResourceKind.VOLUME


def test_only_recorded_owned_resources_are_read_once_each_across_all_rows(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    disk = adopted(installed_bound, "0022", VOLUME)
    script = Script(
        "vast",
        ACCOUNT,
        batch(
            seen("0021", kept.target.label),
            seen("0023", None),
            seen("0024", OURS),
        ),
        batch(volume("0022", disk.target.label)),
    )
    reader = Ledgers()
    report = explicit(installed_bound.root, with_ledger(script, reader), show_all=True)
    assert sorted((r.native_id, k) for r, k, _ in reader.asked) == [
        ("0021", INSTANCE),
        ("0022", VOLUME),
    ]
    assert {window for _, _, window in reader.asked} == {WINDOW}
    assert report.charge_window == WINDOW
    assert states(report) == [
        ("vast", "0021", "available"),
        ("vast", "0022", "available"),
    ]
    held = {r.ref.native_id: r.charges is None for r in report.resources}
    assert held == {"0021": False, "0024": True, "0022": False}


def test_two_providers_share_one_window_and_are_read_independently(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    other = adopt_second(installed_bound, "0031")
    first, second = Ledgers(), Ledgers()
    vast = Script("vast", ACCOUNT, batch(listing(kept)))
    found = seen("0031", other.target.label, provider="another")
    another = Script("another", SECOND, batch(found))
    report = explicit(
        installed_bound.root, with_ledger(vast, first), with_ledger(another, second)
    )
    assert (first.natives(), second.natives()) == (["0021"], ["0031"])
    assert first.asked[0][2] == second.asked[0][2] == WINDOW
    assert report.status_exit == 0
