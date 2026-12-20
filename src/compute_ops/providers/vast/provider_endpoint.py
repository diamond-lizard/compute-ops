#!/usr/bin/env python3
# Read the endpoint an exact provider record names for one instance.
"""A provider record is trusted for an endpoint only if it is exact.

It must name the very instance asked about and carry one literal host and one
unambiguous port. Anything else gives None, never a normalised guess.
"""

from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import checked_host, checked_port
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_payloads import text_under, whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record


def reported_endpoint(record: Record, vast_id: int) -> tuple[str, int] | None:
    """Return the record's host and port only if it is exact for ``vast_id``."""
    description = f"check the endpoint of instance {vast_id}"
    try:
        if whole_number_under(record, "id", description) != vast_id:
            return None
        host = checked_host(text_under(record, "ssh_host", description))
        port = checked_port(whole_number_under(record, "ssh_port", description))
    except VastApiError, UnverifiedPinError:
        return None
    return host, port
