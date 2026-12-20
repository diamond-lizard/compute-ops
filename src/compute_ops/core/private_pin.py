#!/usr/bin/env python3
# Keep a private key record only while a checked SSH command runs.
"""A private, one-record known-hosts file that lives only while ssh runs.

The file is built from the verified record, not copied, and its fingerprint is
read back with the injected reader and must be exactly the recorded one. The
directory and file are removed on every exit, so no pathname outlives the use.
"""

import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.state.pin_files import Reader

PLAIN_PATH = re.compile(r"/[A-Za-z0-9._/-]+")
_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC


def _fingerprints(reader: Reader, path: Path) -> tuple[str, ...]:
    """Read the copy's fingerprints, refusing instead of passing a failure on."""
    try:
        return reader(path)
    except (OSError, ValueError) as error:
        message = "Cannot read the private copy of the pin"
        raise UnverifiedPinError(message) from error


@contextmanager
def private_known_hosts(
    record: str, fingerprint: str, reader: Reader, workspace: Path
) -> Iterator[Path]:
    """Yield the path of a 0600 file holding exactly ``record``, then remove it.

    ``workspace`` is an existing directory the operator trusts and controls,
    chosen explicitly; the file lives in a fresh private child of it. The path
    must need no quoting or expansion by ssh, which splits and expands option
    values; any other location is refused.
    """
    with tempfile.TemporaryDirectory(prefix="pin-", dir=workspace) as directory:
        path = Path(directory, "known_hosts")
        if not PLAIN_PATH.fullmatch(str(path)):
            message = "The temporary location is not a plain path for ssh"
            raise UnverifiedPinError(message)
        with os.fdopen(os.open(path, _FLAGS, 0o600), "w", encoding="ascii") as stream:
            stream.write(record)
        if _fingerprints(reader, path) != (fingerprint,):
            message = "The private copy does not hold exactly the recorded key"
            raise UnverifiedPinError(message)
        yield path
