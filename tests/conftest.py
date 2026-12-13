"""Shared pytest configuration and fixtures for the whole test suite.

The configuration fixtures are assembled from flat module-level pieces rather
than one deeply nested literal, so that this file stays within the project's
indentation limit while still describing a realistic configuration.

The scripted stand-ins live beside the generic engine's tests; their
directory is put on the import path here, once, so that tests anywhere under
tests/ can reuse them without duplicating the fakes.
"""

import copy
import sys
from pathlib import Path
from typing import Any

import pytest

GENERIC_TEST_HELPERS = str(Path(__file__).resolve().parent / "generic")
if GENERIC_TEST_HELPERS not in sys.path:
    sys.path.insert(0, GENERIC_TEST_HELPERS)

RETRY: dict[str, Any] = {
    "initial_backoff_seconds": 2,
    "max_backoff_seconds": 60,
    "max_attempts": 6,
}

GENERIC: dict[str, Any] = {
    "vast_api_key_pass_entry": "vast.ai/api-key",
    "ssh_private_key_path": "~/.ssh/id_ed25519_vast",
    "instance_disk_gb": 64,
    "volume_size_gb": 128,
    "volume_mount_path": "/volume",
    "readiness_timeout_seconds": 300,
    "status_check_interval_seconds": 10,
    "retry": RETRY,
}


@pytest.fixture
def valid_config() -> dict[str, Any]:
    """Return parsed configuration data that passes every generic check.

    A fresh copy each time, so that a test mutating it cannot affect another.
    """
    return copy.deepcopy({"generic": GENERIC})
