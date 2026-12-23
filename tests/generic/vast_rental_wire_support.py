#!/usr/bin/env python3
# Script Vast's HTTP wire by route for whole rentals, recording every request.
"""A fake transport only: no network, no money; answers follow Vast's real shapes."""

import json
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from rental_selection_support import key

from compute_ops.providers.vast.http_types import (
    HttpRequest,
    HttpResponse,
    NetworkFailureError,
)

if TYPE_CHECKING:
    from collections.abc import Callable

USER, PUBKEY, HOST, PORT, NEW = 7, key("a"), "proxy", 100, 4242
OFFER: dict[str, object] = {
    "id": 77,
    "ask_contract_id": 77,
    "machine_id": 20,
    "num_gpus": 1,
    "gpu_name": "RTX 4090",
    "gpu_ram": 24576,
    "dph_total": 0.4,
    "inet_down_cost": 0.01,
    "inet_up_cost": 0.0,
    "is_bid": False,
    "disk_space": 500.0,
}
ROOM: dict[str, object] = {
    "id": 333,
    "machine_id": 20,
    "disk_space": 4096.0,
    "storage_cost": 0.045,
    "storage_total_cost": 0.008,
}
RUNNING = {"id": NEW, "actual_status": "running", "status_msg": ""}
RUNNING |= {"ssh_host": HOST, "ssh_port": PORT, "ssh_user": "root"}
CREATED = HttpResponse(200, b'{"success": true, "new_contract": 4242}')


def answer(data: object) -> HttpResponse:
    """Return one successful JSON answer."""
    return HttpResponse(200, json.dumps(data).encode())


class Wire:
    """Vast as a router: it records requests and keeps what a create made."""

    def __init__(self) -> None:
        """Start with one suitable offer, the operator's key and no instance."""
        self.offers: list[dict[str, object]] = [dict(OFFER)]
        self.rooms: list[dict[str, object]] = [dict(ROOM)]
        self.keys: list[object] = [{"user_id": USER, "public_key": PUBKEY}]
        self.reply: HttpResponse | NetworkFailureError = CREATED
        self.lands = True
        self.record: dict[str, object] | None = None
        self.requests: list[HttpRequest] = []

    def sent(self, method: str) -> list[HttpRequest]:
        """Return every request of one method, such as the PUT create."""
        return [r for r in self.requests if r.method == method]

    def made(self, request: HttpRequest) -> HttpResponse:
        """Take one create: it lands unless scripted otherwise, then reply."""
        label = json.loads(request.body or b"{}")["label"]
        self.record = {**RUNNING, "label": label} if self.lands else None
        if isinstance(self.reply, NetworkFailureError):
            raise self.reply
        return self.reply

    def listing(self) -> HttpResponse:
        """Return the complete instance inventory."""
        rows = [self.record] if self.record else []
        page = {"instances": rows, "total_instances": len(rows), "next_token": None}
        return answer(page)

    def send(self, request: HttpRequest) -> HttpResponse:
        """Record the request and answer by route; anything else fails the test."""
        self.requests.append(request)
        route = (request.method, urlsplit(request.url).path)
        one = f"/api/v0/instances/{NEW}/"
        routes: dict[tuple[str, str], Callable[[], HttpResponse]] = {
            ("GET", "/api/v0/users/current/"): lambda: answer({"id": USER}),
            ("GET", "/api/v0/ssh/"): lambda: answer(self.keys),
            ("POST", "/api/v0/bundles/"): lambda: answer({"offers": self.offers}),
            ("PUT", "/api/v0/asks/77/"): lambda: self.made(request),
            ("GET", one): lambda: answer({"instances": self.record}),
            ("GET", "/api/v1/instances/"): self.listing,
            ("POST", "/api/v0/volumes/search/"): lambda: answer({"offers": self.rooms}),
        }
        if route not in routes:
            message = f"unscripted request {route}"
            raise AssertionError(message)
        return routes[route]()
