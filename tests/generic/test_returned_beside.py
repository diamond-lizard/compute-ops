#!/usr/bin/env python3
# Check returned instances beside other blockers, other issues and other wording.
"""Real state; listings are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

from destroy_resume_support import KindPort, resume, strand
from destroy_support import site_from_bound
from port_support import at
from rent_preview_support import REQUEST, preview, reopened
from rental_later_recovery_support import interrupted
from rental_selection_market_support import NEW
from rental_selection_terms_support import FakeVolumes
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import delete_in_flight, seen_instance
from returned_adoption_support import rental_gone
from returned_listing_support import showing
from returned_scene_support import deleted_record, gone_record, scene_for
from state_fixtures import viewed
from state_support import ACCOUNT

from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.resources import recorded
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base import provider_observation as obs
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.reports.issues import Issue

INSTANCE = ResourceKind.INSTANCE


def issues(place: Site, label: str) -> list[Issue]:
    script = Script("vast", ACCOUNT, batch(seen_instance("9", label)))
    report = build_report(place.bound.root, [script.source()], DEFAULT_TOOL_IDENTITY)
    return list(report.issues)


def test_a_volume_first_rental_stops_before_any_volume_quote(
    installed_site: Site,
) -> None:
    label = deleted_record(installed_site)
    scene = scene_for(installed_site, showing(("9", label)))
    scene.volumes = FakeVolumes()
    found = preview(scene, replace(REQUEST, selection=NEW))
    assert isinstance(found, RentResult)
    assert (found.status, scene.market.calls) == (Status.BLOCKED, ["access"])


def test_unfinished_earlier_work_does_not_hide_a_return(tmp_path: Path) -> None:
    bound = interrupted(tmp_path, "instance")
    label = deleted_record(site_from_bound(bound))
    scene = reopened(bound, obs.Inconclusive.LABELS_UNAVAILABLE)
    assert scene.lookup.calls == []
    scene.listing.answers = [showing(("9", label))]
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert "unresolved" in found.detail
    assert "destroy-instance vast:9" in found.detail


def test_a_changed_label_is_answered_with_the_known_one(installed_site: Site) -> None:
    label = rental_gone(installed_site)
    found = issues(installed_site, "renamed")
    (issue,) = [i for i in found if i.type is IssueType.RETURNED_INSTANCE]
    assert f"restore its tool label {label} in the provider" in (issue.action or "")


def test_a_failed_destroy_stays_beside_the_return(installed_site: Site) -> None:
    label = gone_record(installed_site)
    target = at("9", INSTANCE)
    strand(installed_site, target, tries=1, before=True, record=False)
    resume(installed_site, KindPort([Presence.LIVE]))
    types = {issue.type for issue in issues(installed_site, label)}
    assert {IssueType.RETURNED_INSTANCE, IssueType.DESTROY_FAILED} <= types


def test_a_return_is_reported_during_its_own_delete(installed_site: Site) -> None:
    label = gone_record(installed_site)
    with viewed(installed_site.bound.root) as db:
        record = recorded(db, ResourceId("vast", "9"), INSTANCE)
    assert record is not None
    with writer(installed_site.bound.root) as owner:
        delete_in_flight(owner, installed_site.bound, record)
        types = [issue.type for issue in issues(installed_site, label)]
    assert IssueType.RETURNED_INSTANCE in types
