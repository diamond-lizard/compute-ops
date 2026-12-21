#!/usr/bin/env python3
# Build report rows with chosen current rates, measured usage and adoption state.
"""Each helper names the one observed fact it sets; nothing is spread or guessed."""

from dataclasses import replace
from typing import TYPE_CHECKING

from common_cost_support import rate, transfer_quote, usage
from common_render_rows import instance_row, volume_row

from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
from compute_ops.providers.base.provider_rates import BandwidthRates
from compute_ops.providers.base.provider_usage import TransferUsage

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.providers.base.provider_rates import ObservedRate
    from compute_ops.providers.base.provider_usage import Usage


def _instance(row: ReportRow) -> InstanceInfo:
    info = row.observation
    assert isinstance(info, InstanceInfo)
    return info


def with_compute_rate(row: ReportRow, current: ObservedRate) -> ReportRow:
    """Set the provider's current hourly rate on an instance row."""
    return replace(row, observation=replace(_instance(row), compute_rate=current))


def with_bandwidth(row: ReportRow, current: BandwidthRates) -> ReportRow:
    """Set the provider's current transfer rates on an instance row."""
    return replace(row, observation=replace(_instance(row), bandwidth=current))


def with_storage_rate(row: ReportRow, current: ObservedRate) -> ReportRow:
    """Set the provider's current monthly storage rate on a volume row."""
    info = row.observation
    assert isinstance(info, VolumeInfo)
    return replace(row, observation=replace(info, storage_rate=current))


def metered(
    row: ReportRow, *, inbound: Usage | None = None, outbound: Usage | None = None
) -> ReportRow:
    """Attach measured transfer to an instance row."""
    found = TransferUsage(inbound=inbound, outbound=outbound)
    return replace(row, observation=replace(_instance(row), transfer_usage=found))


def rented() -> ReportRow:
    """Build a rented instance with differing current rates and measured inbound."""
    base = instance_row("1", quote=transfer_quote("0.1", "0.5"))
    bandwidth = BandwidthRates(inbound=rate("0", "GB"))
    base = with_bandwidth(with_compute_rate(base, rate("9", "hour")), bandwidth)
    return metered(base, inbound=usage("20"))


def adopted_volume(native: str, size: int | None) -> ReportRow:
    """Build a manually adopted volume with only a current monthly rate."""
    row = volume_row(native, size=size)
    return with_storage_rate(row, rate("0.3", "GB/month"))
