#!/usr/bin/env python3
# Share the proof and the scripted pages the Vast report inventory tests answer with.
"""Small builders for instance pages and the requests a scripted transport saw."""

import json
from typing import TYPE_CHECKING

from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from fake_transport import ScriptedTransport

PROOF = VerifiedAccount("vast", "account-1", 1_700_000_000_000_000)


def instance(identifier: int) -> dict[str, object]:
    return {"id": identifier, "actual_status": "running", "label": f"l{identifier}"}


def page(rows: list[dict[str, object]], count: int, token: str | None = None) -> str:
    return json.dumps(
        {"instances": rows, "total_instances": count, "next_token": token}
    )


def requests(transport: ScriptedTransport) -> list[tuple[str, str]]:
    return [
        (request.method, request.url.split("?")[0].rsplit("/api", 1)[1])
        for request in transport.requests
    ]
