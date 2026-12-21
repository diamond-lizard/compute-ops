"""A kind the provider cannot list leaves its recorded resources unassessed."""

from typing import TYPE_CHECKING

from common_report_support import report_of, seen
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.inventory_results import Coverage, Reason
from compute_ops.core.reports.report_types import ProviderProblem
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME


def test_a_recorded_volume_nobody_can_list_makes_the_report_incomplete(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    adopted(installed_bound, "0022", VOLUME)
    script = Script("vast", ACCOUNT, batch(seen("0021", kept.target.label)))
    report = report_of(installed_bound.root, script)
    assert report.provider_errors == (
        ProviderProblem("vast", VOLUME, Coverage.UNSUPPORTED, Reason.UNAVAILABLE, None),
    )
    assert (report.status_exit, report.reconcile_exit) == (3, 3)
    assert report.issues == ()
    (row,) = report.resources
    assert (row.ref.native_id, row.recorded) == ("0021", True)
    assert script.calls == ["access", "instances"]


def test_only_a_recorded_instance_leaves_the_unsupported_volumes_unremarked(
    installed_bound: Bound,
) -> None:
    kept = adopted(installed_bound, "0021", INSTANCE)
    script = Script("vast", ACCOUNT, batch(seen("0021", kept.target.label)))
    report = report_of(installed_bound.root, script)
    assert (report.provider_errors, report.status_exit) == ((), 0)
