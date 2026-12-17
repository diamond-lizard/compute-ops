"""The shape of the generic half of the operator's configuration.

Only settings the generic vast.ai engine itself uses appear here. Whatever a
program-specific layer needs is that layer's own business to describe and to
validate; this package must never learn what those settings mean, so that it
can be reused unchanged by a project provisioning some other program.

Note what is absent: there is no field into which a vast.ai API key could be
placed. The key is read from `pass` at the moment it is used, and configuration
holds only the name of the entry to read it from.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class RetryConfig:
    """How a transient vast.ai failure is waited out and eventually given up on."""

    initial_backoff_seconds: int
    max_backoff_seconds: int
    max_attempts: int


@dataclass(frozen=True)
class GenericConfig:
    """Everything the generic vast.ai engine needs from the operator.

    Passed to whatever needs it as an ordinary argument, never reached for
    through a global, so that a test can construct one directly.
    """

    vast_api_key_pass_entry: str
    ssh_private_key_path: Path
    instance_disk_gb: int
    volume_size_gb: int
    volume_mount_path: str
    readiness_timeout_seconds: int
    status_check_interval_seconds: int
    retry: RetryConfig
