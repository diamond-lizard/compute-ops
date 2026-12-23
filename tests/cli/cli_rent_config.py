#!/usr/bin/env python3
# Imported by the rent-instance test support to write one complete settings file.
"""Name every value a rental and its failure paths require."""

from typing import TYPE_CHECKING

from cli_search_support import READ

if TYPE_CHECKING:
    from pathlib import Path


def settings(state: Path, key: Path) -> dict[str, object]:
    """Return complete rental settings for one state area and private key."""
    return {
        **READ,
        "state_dir": str(state),
        "ssh_private_key_path": str(key),
        "gpu_count": 1,
        "min_gpu_ram_gb": 21,
        "disk_gb": 64,
        "image": "img",
        "readiness_timeout_seconds": 600,
        "mount_timeout_seconds": 120,
        "status_check_interval_seconds": 10,
        "unclear_outcome_wait_seconds": 60,
        "lock_wait_seconds": 30,
        "cleanup_destroy_attempts": 3,
        "cleanup_destroy_wait_seconds": 30,
    }
