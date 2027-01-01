#!/usr/bin/env python3
# Script Vast billing pages over one requested volume window.
"""Rows are shaped as Vast sends them: no currency or ID, days as UTC midnights."""

import json
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from fake_client import scripted_client

from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_ledger import ChargeWindow
from compute_ops.providers.vast.charge_ledger import read_contract_charges

if TYPE_CHECKING:
    from fake_transport import ScriptedTransport

    from compute_ops.providers.base.provider_ledger import ChargeLedger

REF = ResourceId("vast", "19")
DAY = 86_400
START = 20_717 * DAY  # a UTC midnight
END = START + DAY  # the report day
OPENS, CLOSES = (datetime.fromtimestamp(day, UTC) for day in (START, END))
# Opens and closes mid-day, as a rolling window usually does.
WINDOW = ChargeWindow(
    start=OPENS + timedelta(hours=12), end=CLOSES + timedelta(hours=12)
)
DAYS = ChargeWindow(start=OPENS, end=CLOSES + timedelta(days=1))
FIRST: dict[str, object] = {
    "source": "volume-19",
    "type": "volume",
    "description": "1 day",
    "amount": 0,
    "start": START,
    "end": START,
    "metadata": {"label": "volume"},
    "items": [{"type": "gpu", "amount": 40}],
}


def page(*rows: dict[str, object], count: int, cursor: str | None = None) -> str:
    """Encode a counted billing page for the injected transport."""
    return json.dumps({"results": rows, "total": count, "next_token": cursor})


def ledger(transport: ScriptedTransport, window: ChargeWindow = WINDOW) -> ChargeLedger:
    """Read one volume window; same-number instances are distinct."""
    return read_contract_charges(
        scripted_client(transport), REF, ResourceKind.VOLUME, window=window
    )
