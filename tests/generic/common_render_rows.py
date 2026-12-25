#!/usr/bin/env python3
# Build recorded, unrecorded and foreign report rows for render tests.
"""A row starts recorded and tool-labelled; helpers remove what a case lacks."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

from common_render_facts import LABEL, NOW
from report_inventory_rows import inst, vol

from compute_ops.core.reports.report_types import ReportRow
from compute_ops.core.state.resources import Provenance, Resource, Target
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo


def _row(
    kind: ResourceKind, info: InstanceInfo | VolumeInfo, quote: Quote | None
) -> ReportRow:
    target = Target(info.ref, kind, info.label or "x")
    return ReportRow(
        kind=kind,
        ref=info.ref,
        label=info.label,
        owned=True,
        recorded=True,
        observation=info,
        resource=Resource(target, Provenance.RENTAL, 0, None, None),
        terms=quote,
        connection=None,
    )


def instance_row(
    native: str = "1",
    provider: str = "vast",
    *,
    label: str | None = LABEL,
    quote: Quote | None = None,
    extras: dict[str, dict[str, object]] | None = None,
) -> ReportRow:
    """Build a recorded instance started two hours before the report time."""
    base = replace(inst(provider, native), label=label, extras=extras or {})
    base = replace(base, started_at=NOW - timedelta(hours=2))
    return _row(ResourceKind.INSTANCE, base, quote)


def volume_row(
    native: str = "1",
    provider: str = "vast",
    *,
    quote: Quote | None = None,
    size: int | None = None,
) -> ReportRow:
    """Build a recorded volume of the given verified size."""
    base = replace(vol(provider, native), label=LABEL, size_gb=size)
    return _row(ResourceKind.VOLUME, base, quote)


def unrecorded(found: ReportRow) -> ReportRow:
    """Drop the local record and everything derived from it."""
    return replace(found, recorded=False, resource=None, terms=None, connection=None)


def relabelled(
    found: ReportRow, label: str | None, *, owned: bool = False
) -> ReportRow:
    """List the row under another label; only a recognised one stays owned."""
    info = replace(found.observation, label=label)
    return replace(found, owned=owned, label=label, observation=info)


def foreign(found: ReportRow) -> ReportRow:
    """Give an unrecorded row someone else's label: neither owned nor recorded."""
    return relabelled(unrecorded(found), "not-ours")
