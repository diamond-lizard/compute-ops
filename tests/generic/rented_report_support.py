#!/usr/bin/env python3
# Imported by the rented report tests: render a status report of a rental rig.
"""Only the wire, ssh and the report time are fakes."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from library_api_support import rig_session
from vast_rental_wire_support import Wire, answer

from compute_ops.reports import (
    RenderOptions,
    ReportMode,
    build_report,
    render_report,
)

if TYPE_CHECKING:
    from vast_rental_adapter_support import Rig

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Volumeless(Wire):
    """A rental wire which also lists no volume, as a report asks."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the volume listing here and every other route as a rental."""
        if urlsplit(request.url).path != "/api/v0/volumes/":
            return super().send(request)
        self.requests.append(request)
        return answer({"volumes": []})


def rendered(rig: Rig, *, as_json: bool) -> str:
    """Render a status report of the account now."""
    now = datetime(2026, 1, 1, tzinfo=UTC)
    options = RenderOptions(mode=ReportMode.STATUS, as_json=as_json, now=now)
    return render_report(build_report(rig_session(rig)), options).text
