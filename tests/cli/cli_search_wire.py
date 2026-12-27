#!/usr/bin/env python3
# Imported by cli_search_support: a scripted Vast wire for marketplace reads.
"""Answer the three read routes a search may use and record every request."""

import json
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

BUNDLES = ("POST", "/api/v0/bundles/")
ROOMS = ("POST", "/api/v0/volumes/search/")
VOLUMES = ("GET", "/api/v0/volumes/")

OFFER: dict[str, object] = {
    "id": 77,
    "ask_contract_id": 77,
    "machine_id": 20,
    "num_gpus": 2,
    "gpu_name": "RTX 4090",
    "gpu_ram": 24576,
    "dph_total": 0.4,
    "inet_down_cost": 0.01,
    "inet_up_cost": 0.0,
    "is_bid": False,
    "disk_space": 500.0,
    "geolocation": "DE",
    "verification": "verified",
    "reliability": 0.99,
}
ROOM: dict[str, object] = {
    "id": 333,
    "machine_id": 20,
    "disk_space": 4096.0,
    "storage_cost": 0.045,
    "storage_total_cost": 0.0005,
}
VOLUME: dict[str, object] = {"id": 55, "machine_id": 20, "status": "running"}


@dataclass
class Wire:
    """A fake transport only; an unscripted route fails the test."""

    offers: list[dict[str, object]] = field(default_factory=lambda: [dict(OFFER)])
    volumes: list[dict[str, object]] = field(default_factory=lambda: [dict(VOLUME)])
    status: int = 200
    requests: list[HttpRequest] = field(default_factory=list)

    def send(self, request: HttpRequest) -> HttpResponse:
        """Record the request and answer it by method and path."""
        self.requests.append(request)
        if self.status != 200:
            return HttpResponse(self.status, b'{"msg": "refused"}')
        bodies: dict[tuple[str, str], object] = {
            BUNDLES: {"offers": self.offers},
            ROOMS: {"offers": [ROOM]},
            VOLUMES: {"volumes": self.volumes},
        }
        return HttpResponse(200, json.dumps(bodies[self.route(request)]).encode())

    def route(self, request: HttpRequest) -> tuple[str, str]:
        """Return the method and path of one request."""
        return request.method, urlsplit(request.url).path

    def routes(self) -> list[tuple[str, str]]:
        """Return every route used, in order."""
        return [self.route(request) for request in self.requests]

    def query(self) -> object:
        """Return the JSON body of the last request."""
        return json.loads(self.requests[-1].body or b"null")
