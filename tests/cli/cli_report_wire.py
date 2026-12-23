#!/usr/bin/env python3
# Imported by the report CLI tests: one scripted account behind the provider wire.
"""Answer the read routes a report uses and remember each request."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from fake_transport import ok
from vast_report_support import instance, page

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


@dataclass
class Listings:
    """An account with the given rows, then instances carrying other labels."""

    foreign: int = 0
    rows: list[dict[str, object]] = field(default_factory=list)
    requests: list[HttpRequest] = field(default_factory=list)

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the inventory and empty charge reads and remember them."""
        self.requests.append(request)
        if "/volumes/" in request.url:
            return ok('{"volumes": []}')
        if "/charges/" in request.url:
            return ok('{"results": [], "total": 0, "next_token": null}')
        others = [instance(number) for number in range(1, self.foreign + 1)]
        rows = [*self.rows, *others]
        return ok(page(rows, len(rows)))
