#!/usr/bin/env python3
# Ask for connection data only where a row is eligible for it.
"""No lookup for foreign, unrecorded, volume or endpoint-less rows."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_connection import connect
from compute_ops.core.usable_known_hosts import PinLookup
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_inventory import InstanceInfo

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import ProviderInventory
    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.verified_account import VerifiedAccount

type Connector = Callable[
    [InstanceInfo, Path, PinLookup, ToolIdentity], ReportConnection | None
]


@dataclass(frozen=True, slots=True)
class ConnectionSetup:
    """Operator key and fingerprint reader; without one, no pin is ever read."""

    key: Path
    reader: Reader
    connector: Connector = connect


def proofs_of(providers: Iterable[ProviderInventory]) -> dict[str, VerifiedAccount]:
    """Accounts proven for bound providers whose listing was not refused."""
    return {
        p.name: p.account
        for p in providers
        if p.bound and p.fault is None and p.account is not None
    }


def linked(
    row: ReportRow,
    root: Path,
    setup: ConnectionSetup,
    proofs: Mapping[str, VerifiedAccount],
    tool: ToolIdentity,
) -> ReportRow:
    """Attach connection data to an owned, recorded instance with an endpoint."""
    seen = row.observation
    proof = proofs.get(row.ref.provider)
    if not (
        row.owned
        and row.resource is not None
        and row.kind is ResourceKind.INSTANCE
        and isinstance(seen, InstanceInfo)
        and seen.endpoint is not None
        and proof is not None
        and proof.provider == row.ref.provider
    ):
        return row
    lookup = PinLookup(root, proof, setup.reader)
    return replace(row, connection=setup.connector(seen, setup.key, lookup, tool))
