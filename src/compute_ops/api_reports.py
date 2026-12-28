#!/usr/bin/env python3
# Imported through compute_ops.reports: the reads that need an open session.
"""Feed the report and the searches from one session; nothing here writes."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core import search
from compute_ops.core.reports.report_service import build_report as assemble_report
from compute_ops.providers.vast.charge_ledger import read_contract_charges
from compute_ops.providers.vast.marketplace import VastMarketplace
from compute_ops.providers.vast.report_inventory import report_inventory

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.api_types import VastSession
    from compute_ops.core.reports.report_billing_types import ChargeRequest
    from compute_ops.core.reports.report_links import ConnectionSetup
    from compute_ops.core.reports.report_recovery_types import RecoveryReport
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import ChargeLedger, ChargeWindow
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
    from compute_ops.providers.vast.vast_client import VastClient


def _ledger(
    client: VastClient, ref: ResourceId, kind: ResourceKind, window: ChargeWindow
) -> ChargeLedger:
    """Read one resource's charges; coverage is never claimed to be complete."""
    return read_contract_charges(client, ref, kind, window=window)


def build_report(
    session: VastSession,
    *,
    show_all: bool = False,
    connections: ConnectionSetup | None = None,
    charges: ChargeRequest | None = None,
) -> RecoveryReport:
    """Reconcile recorded state with the account's listings, changing neither.

    Billed charges are read only when ``charges`` asks for them.
    """
    local = session.local
    scope = report_inventory(session.client, session.verify)
    if charges is not None:
        scope = replace(scope, read_charges=partial(_ledger, session.client))
    return assemble_report(
        local.root,
        (scope,),
        local.tool,
        show_all=show_all,
        connections=connections,
        charges=charges,
    )


def search_instances(
    session: VastSession, query: search.InstanceQuery
) -> Sequence[Quote]:
    """Return instance quotes that meet the requirement, blacklisted ones too."""
    return search.search_instances(VastMarketplace(session.client), query)


def search_with_volume(
    session: VastSession, query: search.InstanceQuery, volume: ResourceId
) -> Sequence[Quote]:
    """Return quotes able to attach the existing volume, blacklisted ones too."""
    return search.search_with_volume(VastMarketplace(session.client), query, volume)


def search_capacity(
    session: VastSession,
    size_gb: int,
    raw_filters: Sequence[str] = (),
    *,
    limit: int = 100,
) -> Sequence[VolumeQuote]:
    """Return quotes for a new volume of the given size, blacklisted ones too."""
    market = VastMarketplace(session.client)
    return search.search_capacity(market, size_gb, raw_filters, limit=limit)
