#!/usr/bin/env python3
# Project one Vast instance for reports without inventing readiness facts.
"""Decode what status and cost reports show of one instance, never a guess."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.vast.fresh_account import AccountCheck
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.provider_endpoint import reported_endpoint
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError
from compute_ops.providers.vast.vast_instances import get_instance
from compute_ops.providers.vast.vast_payloads import optional_number, whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

DESCRIPTION = "decode a Vast instance for a report"


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportInstance:
    """What a report may show; every field is None where the provider gave none."""

    ref: ResourceId
    started_at: float | None
    inbound_cost: float | None
    outbound_cost: float | None
    endpoint: tuple[str, int] | None


class ReportSource(Protocol):
    """Observe one instance as the provider contract does, for reports only."""

    def get_instance(self, ref: ResourceId) -> LookupResult[ReportInstance]:
        """Observe the exact provider-qualified instance."""
        ...


def project(record: Record, ref: ResourceId) -> ReportInstance:
    """Project a record already known to be this instance's; never raises."""
    return ReportInstance(
        ref=ref,
        started_at=started_at(record),
        inbound_cost=optional_number(record, "inet_down_cost"),
        outbound_cost=optional_number(record, "inet_up_cost"),
        endpoint=reported_endpoint(record, native_number(ref.native_id)),
    )


def _decided(record: Record | None, ref: ResourceId) -> LookupResult[ReportInstance]:
    if record is None:
        return CompleteNegative()
    if whole_number_under(record, "id", DESCRIPTION) != native_number(ref.native_id):
        return Inconclusive.INCOMPLETE_INVENTORY
    return ExactMatch(project(record, ref))


@dataclass(frozen=True, slots=True)
class VastReportSource:
    """Read one instance by its own identifier and verify who answered."""

    client: VastClient

    def get_instance(self, ref: ResourceId) -> LookupResult[ReportInstance]:
        """Return an exact match, a complete negative or why nothing was decided."""
        identifier = native_number(ref.native_id) if ref.provider == "vast" else 0
        if identifier <= 0:
            message = "expected a positive Vast instance reference"
            raise ValueError(message)
        try:
            return _decided(get_instance(self.client, identifier), ref)
        except MalformedResponseError:
            return Inconclusive.INCOMPLETE_INVENTORY
        except VastApiError:
            return Inconclusive.FAILED_READ


@dataclass(frozen=True, slots=True)
class ReportRun:
    """One report run's reads and its single shared account proof."""

    source: ReportSource
    account: AccountCheck | None


def report_run(client: VastClient, verify: AccountVerifier | None) -> ReportRun:
    """Compose a report run: the client's reads and one shared account proof."""
    return ReportRun(VastReportSource(client), AccountCheck(client, verify))
