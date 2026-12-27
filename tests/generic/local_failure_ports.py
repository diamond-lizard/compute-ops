#!/usr/bin/env python3
# Imported by the local failure tests: provider ports which change as they act.
"""A deletion port which fails the disk, and a wire on which deletes work."""

import sqlite3
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from destroy_resume_support import KindPort
from local_failure_support import FULL
from vast_rental_wire_support import NEW, Wire, answer

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from unsaved_create_support import Clock

    from compute_ops.core.deletion_port import Target
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Arming(KindPort):
    """A port which fills the disk as a delete has left."""

    def __init__(self, clock: Clock) -> None:
        """Acknowledge deletes and fail the given clock afterwards."""
        super().__init__([Presence.LIVE], [Sent(Reply.DELETED)] * 2)
        self.clock = clock

    def send(self, target: Target) -> Sent:
        """Send, then make the next write fail."""
        reply = KindPort.send(self, target)
        self.clock.failures.append(sqlite3.OperationalError(FULL))
        return reply


class Deletable(Wire):
    """A rental wire on which the rented instance can be destroyed."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Acknowledge the delete and stop listing the instance."""
        route = (request.method, urlsplit(request.url).path)
        if route != ("DELETE", f"/api/v0/instances/{NEW}/"):
            return super().send(request)
        self.requests.append(request)
        self.record = None
        return answer({"success": True})
