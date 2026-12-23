#!/usr/bin/env python3
# Imported by the account owner tests: scripted user and API key replies.
"""Rows carry a marker standing for key material that must never be quoted."""

import json
from typing import TYPE_CHECKING

from fake_transport import ok

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

SECRET = "SECRET-ROW-KEY-MATERIAL"
INSTANT = 1_700_000_000_000_000


def clock() -> int:
    return INSTANT


def user(account: object = 42, key_id: object = 7) -> HttpResponse:
    return ok(json.dumps({"id": account, "key_id": key_id}))


def row(**changed: object) -> dict[str, object]:
    base: dict[str, object] = {"id": 7, "user_id": 42, "team_id": None}
    return {**base, "key": SECRET, **changed}


def listing(*rows: object) -> HttpResponse:
    return ok(json.dumps({"apikeys": list(rows)}))
