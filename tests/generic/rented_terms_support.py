#!/usr/bin/env python3
# Script what a new Vast instance reports about price and disk, read by read.
"""A rental wire whose instance record carries the scripted terms of each read."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from vast_rental_wire_support import NEW, Wire, answer

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ONE = f"/api/v0/instances/{NEW}/"
MATCHING: dict[str, object] = {"dph_total": 0.4, "disk_space": 64.0}
DIFFERING: dict[str, object] = {"dph_total": 0.5, "disk_space": 32.0}
NAMED = "Warning: instance vast:4242 reported "
UNDO = " To destroy it: compute-ops destroy-instance vast:4242"
PRICE = f"{NAMED}a price of 0.5 USD/hour; the accepted price is 0.4 USD/hour."
DISK = f"{NAMED}32.0 GiB of disk; the accepted size is 64 GiB."
UNCOMPARED = "was not compared with the accepted terms."
NO_PRICE = f"Instance vast:4242: the hourly price {UNCOMPARED}"
NO_DISK = f"Instance vast:4242: the allocated disk {UNCOMPARED}"


class Reporting(Wire):
    """Read ``n`` of the instance adds ``reports[n]``; the last one then repeats."""

    def __init__(
        self, *reports: dict[str, object], hidden: int = 0, destroys: bool = True
    ) -> None:
        """Hide the endpoint from the first ``hidden`` reads; a delete may not land."""
        super().__init__()
        self.reports = reports or ({},)
        self.hidden, self.destroys, self.reads = hidden, destroys, 0

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer a detail read with its scripted terms; all else as a rental."""
        route = (request.method, urlsplit(request.url).path)
        if route == ("DELETE", ONE):
            self.requests.append(request)
            self.record = None if self.destroys else self.record
            return answer({"success": True})
        stored = self.record
        if route != ("GET", ONE) or stored is None:
            return super().send(request)
        shown = {**stored, **self.reports[min(self.reads, len(self.reports) - 1)]}
        if self.reads < self.hidden:
            shown = {k: v for k, v in shown.items() if k[:4] != "ssh_"}
        self.reads += 1
        self.record = shown
        response = super().send(request)
        self.record = stored
        return response


def warnings(text: str) -> list[str]:
    """Return the lines warning of a difference."""
    return [line for line in text.splitlines() if line.startswith(NAMED)]


def routes(wire: Wire) -> list[tuple[str, str]]:
    """Return every request's method and path, in order."""
    return [(r.method, urlsplit(r.url).path) for r in wire.requests]
