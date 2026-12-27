#!/usr/bin/env python3
# Imported by the damaged record tests of a pending delete as the scripted provider.
"""List the instance until a delete acts on it, or die as a delete leaves."""

from typing import TYPE_CHECKING

from cli_rent_wire import RentWire
from destroy_answers import EMPTY, GONE
from fake_transport import ScriptedTransport, ok
from test_cli_damaged_identity_pending import PRESENT, Deleting
from vast_rental_wire_support import NEW

if TYPE_CHECKING:
    from fake_transport import Answer

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

_LISTED = ok(
    f'{{"instances": [{{"id": {NEW}}}], "total_instances": 1, "next_token": null}}'
)


class Provider(ScriptedTransport):
    """List the instance until a delete which it acts on, across many runs."""

    def __init__(self, reply: Answer, *, removes: bool) -> None:
        """Answer every delete with ``reply``; ``removes`` says whether it works."""
        super().__init__([])
        self.reply, self.removes, self.listed = reply, removes, True

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer by route from what is listed now."""
        if request.method == "DELETE":
            self.listed = self.listed and not self.removes
            answer = self.reply
        else:
            whole = "/api/v1/" in request.url
            present, absent = (_LISTED, EMPTY) if whole else (PRESENT, GONE)
            answer = present if self.listed else absent
        self.answers.append(answer)
        return super().send(request)


def acknowledging() -> Provider:
    """Return a provider which acknowledges a delete and drops the instance."""
    return Provider(ok('{"success": true}'), removes=True)


class Killed(BaseException):
    """Stands for the process dying; a rental handles every ordinary error."""


class CutCleanup(Deleting):
    """Die as the rental's own cleanup delete leaves."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer as a rental up to the delete."""
        if request.method == "DELETE":
            message = "killed while sending"
            raise Killed(message)
        return RentWire.send(self, request)
