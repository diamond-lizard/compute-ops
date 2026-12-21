#!/usr/bin/env python3
# Script Vast billing pages over one fixed volume window.
"""Scripted Vast billing pages and a fixed volume window for ledger tests."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from fake_client import scripted_client

from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_ledger import ChargeWindow
from compute_ops.providers.vast.charge_ledger import read_contract_charges

if TYPE_CHECKING:
    from fake_transport import ScriptedTransport

    from compute_ops.providers.base.provider_ledger import ChargeLedger

REF = ResourceId("vast", "19")
START, END = 1_790_000_000, 1_790_086_400
WINDOW = ChargeWindow(
    start=datetime.fromtimestamp(START, UTC), end=datetime.fromtimestamp(END, UTC)
)
FIRST: dict[str, object] = {
    "id": "first",
    "source": "volume-19",
    "type": "volume",
    "currency": "USD",
    "amount": 0,
    "start": START,
    "end": START,
    "items": [{"type": "gpu", "amount": 40}],
}


def page(*rows: dict[str, object], count: int, cursor: str | None = None) -> str:
    """Encode a counted billing page for the injected transport."""
    return json.dumps({"results": rows, "total": count, "next_token": cursor})


def ledger(transport: ScriptedTransport, window: ChargeWindow = WINDOW) -> ChargeLedger:
    """Read one fixed volume window; same-number instances are distinct."""
    return read_contract_charges(
        scripted_client(transport), REF, ResourceKind.VOLUME, window=window
    )
