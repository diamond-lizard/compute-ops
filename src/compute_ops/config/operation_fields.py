#!/usr/bin/env python3
# Define the explicit file inputs shared by operation resolvers and setup checks.
"""Validate operation policy values without filling runtime defaults."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.config.effective_values import EffectiveSettingError, Setting
from compute_ops.config.scalar_types import nonblank_text, positive_integer
from compute_ops.core.guest_path import is_requestable_mount_path

if TYPE_CHECKING:
    from compute_ops.config.effective_values import Inputs


def _count(path: str, option: str | None = None) -> Setting[int]:
    return Setting(path, positive_integer, "expected a positive integer", option)


def _remote_path(value: object) -> str:
    path = nonblank_text(value)
    if not is_requestable_mount_path(path):
        message = "not one canonical absolute remote path without U+FFFD"
        raise ValueError(message)
    return path


SSH_KEY_PATH = Setting(
    "ssh_private_key_path", nonblank_text, "expected a nonblank path"
)
IMAGE = Setting("image", nonblank_text, "expected a nonblank image", "--image")
MOUNT_PATH = Setting(
    "mount_path",
    _remote_path,
    "expected a canonical mount path without U+FFFD",
    "--mount-path",
)
NEW_VOLUME_GB = _count("new_volume_gb", "--new-volume-gb")
READINESS_WAIT = _count("readiness_timeout_seconds")
MOUNT_WAIT = _count("mount_timeout_seconds")
STATUS_INTERVAL = _count("status_check_interval_seconds")
UNCLEAR_WAIT = _count("unclear_outcome_wait_seconds")
LOCK_WAIT = _count("lock_wait_seconds")
DELETE_ATTEMPTS = _count("cleanup_destroy_attempts")
DELETE_WAIT = _count("cleanup_destroy_wait_seconds")
CHARGES_DAYS = _count("charges_lookback_days")


def operator_key_path(inputs: Inputs, *, home: Path | None = None) -> Path:
    """Expand a configured private-key path without reading or registering it."""
    path = Path(inputs.require(SSH_KEY_PATH))
    if home is not None and path.parts[:1] == ("~",):
        return home.joinpath(*path.parts[1:])
    try:
        return path.expanduser()
    except RuntimeError:
        raise EffectiveSettingError(
            SSH_KEY_PATH.path, "could not expand the configured home"
        ) from None


@dataclass(frozen=True, slots=True)
class CleanupBudget:
    """A new delete operation's allowed dispatches and wait between them."""

    attempts: int
    wait_seconds: int


def cleanup_budget(inputs: Inputs) -> CleanupBudget:
    """Read a new operation budget, never overriding a recorded budget."""
    return CleanupBudget(inputs.require(DELETE_ATTEMPTS), inputs.require(DELETE_WAIT))
