#!/usr/bin/env python3
# Imported by compute_ops.core.setup for the checks which need no provider.
"""Report the local inputs: the SSH key pair and the state directory."""

from typing import TYPE_CHECKING

from compute_ops.core.check_results import (
    SSH_KEY,
    STATE_DIRECTORY,
    failed,
    not_attempted,
    passed,
)
from compute_ops.providers.base.key_registration import key_material

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.check_results import CheckResult


def key_check(
    path: Path | None, read_key: Callable[[Path], str]
) -> tuple[CheckResult, str | None]:
    """Return the key line, and the public key material if it is usable."""
    if path is None:
        return not_attempted(SSH_KEY, "ssh_private_key_path is not usable"), None
    try:
        key = read_key(path)
    except OSError, UnicodeError:
        return failed(SSH_KEY, "the configured SSH key pair cannot be read"), None
    try:
        material = key_material(key)
    except ValueError:
        return failed(
            SSH_KEY, "ssh_private_key_path companion is not an OpenSSH public key"
        ), None
    return passed(
        SSH_KEY, "the configured key and its public companion are readable"
    ), material


def state_checks(
    path: Path | None, check: Callable[[Path], CheckResult] | None
) -> list[CheckResult]:
    """Return the state directory line, or none when the caller gave no check."""
    if check is None:
        return []
    if path is None:
        return [not_attempted(STATE_DIRECTORY, "state_dir is not usable")]
    return [check(path)]
