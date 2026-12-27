#!/usr/bin/env python3
# Imported by the startup-failure CLI test as the scripted provider.
"""A rental wire whose new instance stays loading with a build error."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from cli_rent_wire import RentWire
from vast_rental_wire_support import NEW, answer

if TYPE_CHECKING:
    from fake_waiting import FakeClock

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ONE = f"/api/v0/instances/{NEW}/"
SAID = "docker_build() error writing dockerfile"


class Broken(RentWire):
    """Reads of the instance are counted from zero and scripted by that number."""

    clock: FakeClock
    began: float | None = None
    deleted: float | None = None

    def __init__(
        self,
        appears: int = 0,
        changed: dict[int, dict[str, object]] | None = None,
        unshown: range = range(0),
    ) -> None:
        """Name the endpoint from read ``appears`` on.

        ``changed`` alters single reads; the ``unshown`` ones omit the instance.
        """
        super().__init__()
        self.appears, self.changed = appears, changed or {}
        self.unshown, self.reads = unshown, 0

    def send(self, request: HttpRequest) -> HttpResponse:
        """Script the instance's reads and delete; all else as a rental."""
        route = (request.method, urlsplit(request.url).path)
        if route == ("DELETE", ONE):
            self.requests.append(request)
            self.record, self.deleted = None, self.clock.now
            return answer({"success": True})
        if route != ("GET", ONE) or self.record is None:
            return super().send(request)
        self.requests.append(request)
        self.began = self.clock.now if self.began is None else self.began
        index, self.reads = self.reads, self.reads + 1
        if index in self.unshown:
            return answer({"instances": None})
        kept = {
            k: v
            for k, v in self.record.items()
            if index >= self.appears or not k.startswith("ssh_")
        }
        kept |= {"actual_status": "loading", "status_msg": SAID}
        return answer({"instances": kept | self.changed.get(index, {})})
