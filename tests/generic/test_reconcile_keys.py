#!/usr/bin/env python3
# Check that pin files without an instance record are reported, qualified by slot.
"""Tests for the leftover pin files a reconciliation names."""

from typing import TYPE_CHECKING

from destroy_records import pinned_instance
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from pin_support import write_key
from rental_fixtures import running
from report_support import NOW, client_for, completed, listed
from resource_fixtures import destroyed, live

from compute_ops.core.reconcile_types import exit_status
from compute_ops.core.reconcile_work_types import OrphanedKey, describe_key
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.reconcile import reconcile
from compute_ops.providers.vast.reconcile_view import reconcile_payload
from compute_ops.providers.vast.report_instance_source import VastReportSource

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

SLOT = "0000000000000001"


def test_a_pin_file_whose_instance_is_gone_is_named_by_its_slot(
    installed_site: Site,
) -> None:
    place = installed_site
    destroyed(place.bound, live(pinned_instance(place, "9")))
    result = reconcile(client_for([]), place.access)
    kept = OrphanedKey(SLOT, ResourceId("vast", "9"))
    assert result.orphaned_host_keys == (kept,)
    assert describe_key(kept) == f"vast:9 (pin file {SLOT})"
    assert exit_status(result) == 4


def test_a_pin_file_nothing_reserved_is_reported_without_an_instance(
    installed_site: Site,
) -> None:
    place = installed_site
    completed(place, "9")
    stray = place.bound.root / "active" / "known-hosts" / "00000000000000ff"
    write_key(stray, "SHA256:stray")
    result = reconcile(client_for([listed(9)]), place.access)
    assert result.orphaned_host_keys == (OrphanedKey(stray.name, None),)


def test_a_removal_under_running_work_is_not_a_leftover(installed_site: Site) -> None:
    place = installed_site
    destroyed(place.bound, live(pinned_instance(place, "9")))
    with running(place.bound) as run:
        result = reconcile(client_for([]), place.access)
        assert run.attempt.op_id in [w.op_id for w in result.active]
    assert result.orphaned_host_keys == ()


def test_the_payload_names_a_leftover_key_by_instance_and_slot(
    installed_site: Site,
) -> None:
    place = installed_site
    destroyed(place.bound, live(pinned_instance(place, "9")))
    report = reconcile(client_for([]), place.access)
    source = VastReportSource(scripted_client(ScriptedTransport([])))
    payload = reconcile_payload(source, report, NOW)
    assert payload["orphaned_host_keys"] == [f"vast:9 (pin file {SLOT})"]
