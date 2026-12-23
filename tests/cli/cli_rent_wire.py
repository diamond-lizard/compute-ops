#!/usr/bin/env python3
# Imported by the rent-instance test support as the scripted provider.
"""Add the volume listing the warning check reads to the rental wire."""

from typing import TYPE_CHECKING, Never
from urllib.parse import urlsplit

from vast_rental_wire_support import Wire, answer

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


def unused_transport() -> Never:
    """Fail if a rental opens the marketplace transport beside its session."""
    message = "A rental opens its own session, never this transport"
    raise AssertionError(message)


class RentWire(Wire):
    """A rental wire with a scripted volume listing and a hook run during it."""

    volumes: HttpResponse
    during: Callable[[], object]

    def __init__(self) -> None:
        """Start with no volume and nothing happening during the listing."""
        super().__init__()
        self.volumes = answer({"volumes": []})
        self.during = lambda: None

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the volume listing here and every other route as a rental."""
        route = (request.method, urlsplit(request.url).path)
        if route != ("GET", "/api/v0/volumes/"):
            return super().send(request)
        self.requests.append(request)
        self.during()
        return self.volumes
