#!/usr/bin/env python3
# Script a whole Vast rental which creates, lists, attaches and deletes a volume.
"""A routed fake only: the volume it makes is listed as the test scripts it."""

import json
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

from vast_rental_wire_support import NEW, Wire, answer

from compute_ops.providers.vast.http_types import NetworkFailureError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

VOLUMES: Final = "/api/v0/volumes/"
ONE: Final = f"/api/v0/instances/{NEW}/"
MADE: Final = 55
OFFERS: Final = "/api/v0/bundles/"
LOST: Final = NetworkFailureError("PUT", "https://console.vast.ai" + VOLUMES, "reset")


class Creating(Wire):
    """Vast which makes volume 55 on request and lists it beside ``others``."""

    def __init__(self) -> None:
        """List the volume on the machine of the offer, under the name sent."""
        super().__init__()
        self.others: list[dict[str, object]] = []
        self.changes: dict[str, object] = {}  # what the listed row shows instead
        self.twin: dict[str, object] | None = None  # a second row like the new one
        self.volume_reply: HttpResponse | NetworkFailureError = answer(
            {"success": True, "volume_name": f"V.{MADE}"}
        )
        self.listed, self.exited = True, False
        self.sharers: list[int] = []  # listed as users beside a created instance
        self.lags, self.left = False, list[int]()  # listed after its delete
        self.at_delete: Callable[[], object] = lambda: None  # of the instance
        self.blind = False  # the volume list fails while an instance exists
        self.row: dict[str, object] | None = None
        self.meanwhile: Callable[[], object] = lambda: None  # during a create
        self.moved_to: int | None = None  # machine from the next offer read on

    def create(self, request: HttpRequest) -> HttpResponse:
        """Make the volume, then answer as scripted."""
        body = json.loads(request.body or b"{}")
        self.row = {"id": MADE, "machine_id": 20, "label": body["name"]}
        self.row |= {"disk_space": float(body["size"])} | self.changes
        self.meanwhile()
        if isinstance(self.volume_reply, NetworkFailureError):
            raise self.volume_reply
        return self.volume_reply

    def volumes(self) -> list[dict[str, object]]:
        """Return every listed row; the instance using the volume is named."""
        rows = list(self.others)
        if self.row is None or not self.listed:
            return rows
        used = bool(self.record and self.record.get("volume_info"))
        users = [NEW, *self.sharers] if used else self.left
        rows.append({**self.row, "instances": users})
        if self.twin is not None:
            rows.append({**self.row, "instances": [], **self.twin})
        return rows

    def made(self, request: HttpRequest) -> HttpResponse:
        """Let a created instance name the volume it was asked to mount."""
        reply = super().made(request)
        if self.record is not None:
            info = json.loads(request.body or b"{}").get("volume_info")
            self.record["volume_info"] = info
        return reply

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the volume routes, an exit and deletes; else as any rental."""
        method, path = route = (request.method, urlsplit(request.url).path)
        if route == ("GET", ONE) and self.exited and self.record is not None:
            self.requests.append(request)
            return answer({"instances": {**self.record, "actual_status": "exited"}})
        if path == OFFERS and self.row is not None and self.moved_to is not None:
            self.row["machine_id"] = self.moved_to
        if path != VOLUMES and route != ("DELETE", ONE):
            return super().send(request)
        self.requests.append(request)
        if method == "PUT":
            return self.create(request)
        if method == "GET" and self.blind and self.record is not None:
            raise LOST
        if method == "GET":
            return answer({"volumes": self.volumes()})
        if path == VOLUMES:
            self.row = None
        else:
            self.at_delete()
            self.record, self.left = None, [NEW] if self.lags else []
        return answer({"success": True})
