#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_run; tests supply their own RestoreHost.
"""Name what restoration borrows from the machine."""

import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.api import open_vast_session
from compute_ops.cli.local_maintenance_consent import ask_on_stderr
from compute_ops.core.clock import utc_microseconds
from compute_ops.core.command_runner import run_command
from compute_ops.core.confirmation import Confirmation
from compute_ops.maintenance import KeygenReader
from compute_ops.providers.vast.credentials import read_api_key

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.api import LocalState, RetryConfig, VastSession
    from compute_ops.maintenance import FingerprintReader

type OpenSession = Callable[
    [str, LocalState, RetryConfig], AbstractContextManager[VastSession]
]


@dataclass(frozen=True, slots=True)
class RestoreHost:
    """Environment, credential store, sessions, terminal and clock."""

    env: Mapping[str, str]
    read_key: Callable[[str], str]
    open_session: OpenSession
    confirmation: Confirmation
    pins: FingerprintReader
    clock: Callable[[], int]


def live_host() -> RestoreHost:
    """Use this process, ``pass``, HTTPS, ``ssh-keygen`` and the terminal."""
    return RestoreHost(
        env=os.environ,
        read_key=read_api_key,
        open_session=open_vast_session,
        confirmation=Confirmation(ask=ask_on_stderr),
        pins=KeygenReader(run_command),
        clock=utc_microseconds,
    )
