#!/usr/bin/env python3
# Prove the key an endpoint presents is exactly the independently expected one.
"""One exact record is built from the observation and fingerprinted privately."""

from typing import TYPE_CHECKING

from compute_ops.core.known_host_record import exact_record
from compute_ops.core.private_pin import private_known_hosts
from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pin_files import Reader
    from compute_ops.providers.vast.host_key_types import ObserveHostKey


def observed_record(
    observe: ObserveHostKey,
    reader: Reader,
    workspace: Path,
    endpoint: tuple[str, int],
    expected: str,
) -> bytes:
    """Return the one exact record for the endpoint, or refuse.

    Several records, another endpoint's record and any record whose fingerprint
    is not ``expected`` are refused; the expectation never comes from the
    observation.
    """
    host, port = endpoint
    record = exact_record(observe(host, port), host, port)
    try:
        with private_known_hosts(record, expected, reader, workspace):
            pass
    except UnverifiedPinError as error:
        message = "The key at the endpoint is not provably the expected new key"
        raise UnverifiedPinError(message) from error
    return record.encode("ascii")
