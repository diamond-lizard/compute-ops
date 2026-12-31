#!/usr/bin/env python3
# Turn one report row into its JSON object with known SSH fields and exact extras.
"""Missing stays null; accepted terms, current rates and estimates stay apart."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_json_charges import charges_object
from compute_ops.core.reports.report_json_costs import (
    estimate_object,
    projection_object,
    rates_object,
    transfers_object,
)
from compute_ops.core.reports.report_json_ssh import ssh_object
from compute_ops.core.reports.report_json_terms import terms_object
from compute_ops.core.reports.report_labels import recorded_label
from compute_ops.core.reports.report_resource_notes import history_object
from compute_ops.core.reports.report_rows import saved_of
from compute_ops.core.reports.report_saved_pin import saved_object
from compute_ops.core.reports.report_size_notes import size_object
from compute_ops.providers.base.provider_inventory import VolumeInfo

if TYPE_CHECKING:
    from compute_ops.core.reports.report_cost_rows import RowCosts
    from compute_ops.core.reports.report_types import ReportRow


def _observed(row: ReportRow, costs: RowCosts | None) -> dict[str, object]:
    info = row.observation
    if isinstance(info, VolumeInfo):
        held = info.attached_instances
        return {
            "state": info.state,
            "raw_state": None,
            "size_gb": info.size_gb,
            "attached_instances": None if held is None else list(map(qualified, held)),
            "started_at": None,
            "current_rates": rates_object(costs),
        }
    began = None if info.started_at is None else info.started_at.isoformat()
    return {
        "state": info.state.value,
        "raw_state": info.raw_state,
        "size_gb": None,
        "attached_instances": None,
        "started_at": began,
        "current_rates": rates_object(costs),
    }


def row_object(row: ReportRow, costs: RowCosts | None) -> dict[str, object]:
    """Return one row; cost and connection facts are null when unknown."""
    link = row.connection
    return {
        "kind": row.kind.value,
        "provider": row.ref.provider,
        "id": row.ref.native_id,
        "qualified_id": qualified(row.ref),
        "label": row.label,
        "recorded_label": recorded_label(row),
        "size_difference": size_object(row),
        "owned": row.owned,
        "recorded": row.recorded,
        "provenance": None if row.resource is None else row.resource.provenance.value,
        **_observed(row, costs),
        "extras": {name: dict(body) for name, body in row.observation.extras.items()},
        "terms": terms_object(None if costs is None else row.terms),
        "estimate": estimate_object(None if costs is None else costs.compute),
        "projection": projection_object(
            None if costs is None else costs.accepted_storage
        ),
        "transfer_estimates": transfers_object(costs),
        "current_projection": projection_object(
            None if costs is None else costs.current_storage
        ),
        "charges": charges_object(row.charges),
        "ssh": ssh_object(link),
        "reach": None if link is None else link.reach,
        "history": history_object(row),
        "saved_endpoint": saved_object(saved_of(row)),
    }
