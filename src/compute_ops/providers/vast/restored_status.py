#!/usr/bin/env python3
# Read an instance once and show a restored pin's saved commands with their check.
"""The shared tail of status and retrieval for a pin carried through a restore."""

from typing import TYPE_CHECKING

from compute_ops.core.restored_commands import restored_commands
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import get_instance

if TYPE_CHECKING:
    from compute_ops.core.restored_commands import RestoredPin
    from compute_ops.providers.vast.endpoint_check import EndpointReport
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def read_instance(
    client: VastClient, vast_id: int, *, tolerate: bool
) -> tuple[Record | None, bool]:
    """Read the instance once; report a provider failure instead of raising it.

    ``tolerate`` is true only while a restored pin's local commands are at
    stake. Otherwise a failed lookup raises exactly as it always did.
    """
    try:
        return get_instance(client, vast_id), False
    except VastApiError:
        if not tolerate:
            raise
        return None, True


def restored_fields(
    pin: RestoredPin, report: EndpointReport, remote_path: str | None = None
) -> dict[str, str | None]:
    """Return the saved commands together with the endpoint verdict and note."""
    fields = restored_commands(pin, remote_path)
    fields["endpoint_check"] = report.check.value
    fields["endpoint_note"] = report.note
    return fields
