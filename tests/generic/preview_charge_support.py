#!/usr/bin/env python3
# Imported by the preview tests for billed bandwidth: one started instance.
"""The lookup, ledger rows and wording shared by the charge preview tests."""

from typing import TYPE_CHECKING

from destroy_answers import NOW
from fake_client import scripted_client
from fake_transport import ok

from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import ScriptedTransport

STARTED = ok(
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)
MARKER = "provider-text-marker"
ROW = '{"source": "instance-9", "items": [{"type": "bwd", "amount": 0.512}]}'


def answered(status: int) -> HttpResponse:
    """Return a refusal whose body carries the marker."""
    return HttpResponse(status, f'{{"msg": "{MARKER}"}}'.encode())


def unavailable(cause: str) -> str:
    """Return the clause saying the charges could not be read, and why."""
    return (
        f"; bandwidth charges so far are unavailable ({cause}); "
        "this does not mean zero; "
    )


def shown_detail(place: Site, transport: ScriptedTransport) -> str:
    """Return the detail of the preview for instance 9."""
    client = scripted_client(transport)
    return instance_preview_for(client, place.access, 9, NOW).detail
