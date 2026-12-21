#!/usr/bin/env python3
# Turn one report row into its JSON object with known SSH fields and exact extras.
"""Missing stays null; accepted terms, current rates and estimates stay apart."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_estimates import (
    compute_estimate,
    storage_projection,
)
from compute_ops.core.reports.report_json_terms import rate_object, terms_object
from compute_ops.providers.base.provider_inventory import VolumeInfo

if TYPE_CHECKING:
    from datetime import datetime

    from compute_ops.core.reports.report_connection import ReportConnection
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
    }


def _observed(row: ReportRow) -> dict[str, object]:
    info = row.observation
    if isinstance(info, VolumeInfo):
        held = info.attached_instances
        return {
            "state": info.state,
            "size_gb": info.size_gb,
            "attached_instances": None if held is None else list(map(qualified, held)),
            "started_at": None,
            "current_rates": None,
        }
    began = None if info.started_at is None else info.started_at.isoformat()
    return {
        "state": info.state.value,
        "size_gb": None,
        "attached_instances": None,
        "started_at": began,
        "current_rates": {
            "inbound": rate_object(info.bandwidth.inbound),
            "outbound": rate_object(info.bandwidth.outbound),
        },
    }


def row_object(row: ReportRow, now: datetime) -> dict[str, object]:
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
        **_observed(row),
        "extras": {name: dict(body) for name, body in row.observation.extras.items()},
        "terms": terms_object(row.terms),
        "estimate": compute_estimate(row, now),
        "projection": storage_projection(row),
        "charges": None,
        "ssh": _ssh(link),
        "reach": None if link is None else link.reach,
    }
