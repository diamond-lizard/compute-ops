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
from compute_ops.core.reports.report_json_terms import terms_object
from compute_ops.core.reports.report_pin_origin import pin_object
from compute_ops.core.reports.report_resource_notes import history_object
from compute_ops.core.reports.report_rows import saved_of
from compute_ops.core.reports.report_saved_pin import saved_object
from compute_ops.providers.base.provider_inventory import VolumeInfo

if TYPE_CHECKING:
    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.core.reports.report_cost_rows import RowCosts
    from compute_ops.core.reports.report_types import ReportRow


def _ssh(link: ReportConnection | None) -> dict[str, object] | None:
    if link is None:
        return None
    return {
        "destination": link.destination,
        "options": None if link.options is None else list(link.options),
        "host": link.host,
        "port": link.port,
        "user": link.user,
        "identity_file": str(link.identity_file),
        "known_hosts": None if link.known_hosts is None else str(link.known_hosts),
        "host_key_recorded": link.host_key_recorded,
        "kind": link.kind.value,
        "file_transfer": link.file_transfer,
        "record_command": link.record_command,
        "pin": pin_object(link.pin),
    }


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
        "ssh": _ssh(link),
        "reach": None if link is None else link.reach,
        "history": history_object(row),
        "saved_endpoint": saved_object(saved_of(row)),
    }
