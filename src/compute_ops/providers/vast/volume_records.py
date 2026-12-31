#!/usr/bin/env python3
# Imported by the volume listing read: take its rows only from a whole reply.
"""A listing without a volume counts as its absence, so a doubtful one is refused."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import records_under, whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record


def whole_records(payload: object, description: str) -> list[Record]:
    """Return every volume row of one reply, or raise ``MalformedResponseError``.

    Refused are every sign of a failed or cut-short reply: ``success: false``, a
    paging cursor, an ID that is not a positive whole number and a repeated ID.
    """
    if isinstance(payload, Mapping):
        if payload.get("success") is False:
            raise MalformedResponseError(description, "the listing reports failure")
        if payload.get("next_token") is not None:
            raise MalformedResponseError(description, "unexpected volume cursor")
    records = records_under(payload, "volumes", description)
    numbers = [whole_number_under(row, "id", description) for row in records]
    if any(number <= 0 for number in numbers):
        raise MalformedResponseError(description, "invalid volume identifier")
    if len(set(numbers)) != len(numbers):
        raise MalformedResponseError(description, "duplicate volume identifier")
    return records
