#!/usr/bin/env python3
# Render neutral inventory scenarios as scripted Vast HTTP responses.
"""Exercise the actual Vast read boundaries, not a second Vast decoder."""

import json
from typing import TYPE_CHECKING

from fake_transport import ScriptedTransport, ok, refused

from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from inventory_cases import InventoryCase


def vast_ref(index: int) -> ResourceId:
    """Translate the scenario's row index into its independent Vast identity."""
    return ResourceId("vast", str(19 + index))


def _instance_page(
    rows: Sequence[Mapping[str, object]], count: int, token: str | None
) -> str:
    return json.dumps(
        {"instances": rows, "total_instances": count, "next_token": token}
    )


def instance_pages(case: InventoryCase) -> ScriptedTransport:
    """Split nontrivial inventory across pages and expose an explicit final cursor."""
    if not case.readable:
        return ScriptedTransport([refused(403, "scope", "opaque-account-data")])
    state = "running" if case.state_known else "new-provider-state"
    rows = [
        {"id": 19 + index, "label": label, "actual_status": state}
        for index, label in enumerate(case.labels)
    ]
    count = len(rows) + int(not case.complete)
    if len(rows) < 2:
        return ScriptedTransport([ok(_instance_page(rows, count, None))])
    first = _instance_page(rows[:1], count, "page-two")
    last = _instance_page(rows[1:], count, None)
    return ScriptedTransport([ok(first), ok(last)])


def volume_rows(case: InventoryCase) -> ScriptedTransport:
    """Use the recorded volume envelope; unexpected continuation is unproved."""
    if not case.readable:
        return ScriptedTransport([refused(403, "scope", "opaque-account-data")])
    rows = [{"id": 19 + index, "name": name} for index, name in enumerate(case.labels)]
    body = json.dumps(
        {"volumes": rows, "next_token": None if case.complete else "page-two"}
    )
    return ScriptedTransport([ok(body)])
