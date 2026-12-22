#!/usr/bin/env python3
# Ask for connection data only where a row is eligible for it.
"""No lookup for foreign, unrecorded or volume rows; a saved pin may need none live."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_connection import connect
from compute_ops.core.reports.report_restored_pins import saved_endpoint
from compute_ops.core.reports.report_rows import promoted
from compute_ops.core.state.report_recovery import PinState
from compute_ops.core.usable_known_hosts import PinLookup
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_inventory import InstanceInfo

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import ProviderInventory
    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.core.reports.report_saved_pin import SavedEndpoint
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.verified_account import VerifiedAccount

type Connector = Callable[
    [InstanceInfo, Path, PinLookup, ToolIdentity], ReportConnection | None
]
type Saver = Callable[[InstanceInfo, Path, PinLookup], SavedEndpoint | None]
_SUSPECT = (PinState.CARRIED, PinState.CONFLICT)


@dataclass(frozen=True, slots=True)
class ConnectionSetup:
    """Operator key and fingerprint reader; without one, no pin is ever read."""

    key: Path
    reader: Reader
    connector: Connector = connect
    saver: Saver = saved_endpoint


def proofs_of(providers: Iterable[ProviderInventory]) -> dict[str, VerifiedAccount]:
    """Accounts proven for bound providers whose listing was not refused."""
    return {
        p.name: p.account
        for p in providers
        if p.bound and p.fault is None and p.account is not None
    }


def _restorable(link: ReportConnection | None) -> bool:
    """Whether a restored pin may exist: no judged connection, or a suspect one."""
    if link is None:
        return True
    return link.pin is not None and link.pin.state in _SUSPECT


def linked(
    row: ReportRow,
    root: Path,
    setup: ConnectionSetup,
    proofs: Mapping[str, VerifiedAccount],
    tool: ToolIdentity,
) -> ReportRow:
    """Attach connection data to an owned, recorded instance with an endpoint.

    A carried pin is also described on its saved address, separately, even when
    the provider reports no endpoint now.
    """
    seen = row.observation
    proof = proofs.get(row.ref.provider)
    if not (
        row.owned
        and row.resource is not None
        and row.kind is ResourceKind.INSTANCE
        and isinstance(seen, InstanceInfo)
        and proof is not None
        and proof.provider == row.ref.provider
    ):
        return row
    lookup = PinLookup(root, proof, setup.reader)
    link = None
    if seen.endpoint is not None:
        link = setup.connector(seen, setup.key, lookup, tool)
    saved = setup.saver(seen, setup.key, lookup) if _restorable(link) else None
    return promoted(replace(row, connection=link), saved=saved)
