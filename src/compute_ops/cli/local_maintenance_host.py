#!/usr/bin/env python3
# Imported by compute_ops.cli.local_maintenance_run; tests supply their own Host.
"""Name what the local state commands borrow from the machine."""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.cli.local_maintenance_consent import ask_on_stderr
from compute_ops.core.command_runner import run_command
from compute_ops.core.confirmation import Confirmation
from compute_ops.maintenance import KeygenReader, migrate_state

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from compute_ops.maintenance import (
        FingerprintReader,
        MigrationConfirm,
        MigrationResult,
    )

    type Migrate = Callable[
        [Path, MigrationConfirm, FingerprintReader], MigrationResult
    ]


@dataclass(frozen=True, slots=True)
class Host:
    """The environment, fingerprint tool, terminal and upgrade workflow."""

    env: Mapping[str, str]
    reader: FingerprintReader
    confirmation: Confirmation
    migrate: Migrate


def live_host() -> Host:
    """Use this process's environment, ``ssh-keygen`` and terminal."""
    reader = KeygenReader(run_command)
    terminal = Confirmation(ask=ask_on_stderr)
    return Host(os.environ, reader, terminal, migrate_state)
