#!/usr/bin/env python3
# Create a fresh operator configuration, without parsing or replacing a file.
"""Write generated defaults once; no runtime reader supplies these values."""

import os
from pathlib import Path
from typing import TYPE_CHECKING

from yaml import safe_dump

from compute_ops.config.location import config_path, initial_state_dir
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.core.tool_identity import ToolIdentity


_SETTINGS = """\
ssh_private_key_path: CHANGE_ME
gpu_model: CHANGE_ME
gpu_count: CHANGE_ME
min_gpu_ram_gb: CHANGE_ME
disk_gb: CHANGE_ME
image: CHANGE_ME
new_volume_gb: CHANGE_ME
mount_path: CHANGE_ME
# Failed readiness triggers cleanup. An attachment has its own mount allowance
# in addition to the startup allowance; neither is an overall rental deadline.
readiness_timeout_seconds: 1200
mount_timeout_seconds: 120
charges_lookback_days: 30
status_check_interval_seconds: 10
# Mount and uncertain-outcome waits are choices, not provider latency estimates.
unclear_outcome_wait_seconds: 60
# Bounded settlement after confirmation, not the initial writer lock.
lock_wait_seconds: 30
# Delete tries and the pause between them. Their product also limits the wait
# for the instance list after an acknowledged instance delete.
cleanup_destroy_attempts: 3
cleanup_destroy_wait_seconds: 30
retry:
  initial_backoff_seconds: 2
  max_backoff_seconds: 60
  max_attempts: 6
providers:
  vast:
    api_key_pass_entry: CHANGE_ME
"""


class ConfigAlreadyExistsError(FileExistsError):
    """Report an occupied destination without reading or overwriting it."""

    def __init__(self, path: Path) -> None:
        """Provide only the selected destination in the diagnostic."""
        self.path = path
        super().__init__(f"configuration file already exists: {path}")


def _document(state: Path, home: Path) -> str:
    if state.is_relative_to(home):
        state_text = str(Path("~") / state.relative_to(home))
    else:
        state_text = str(state)
    lead = (
        "# Initial state directory: XDG_STATE_HOME or ~/.local/state,\n"
        "# plus the tool directory.\n"
    )
    return lead + safe_dump({"state_dir": state_text}) + _SETTINGS


def generate_config(
    env: Mapping[str, str],
    *,
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY,
    home: Path | None = None,
    selected: Path | None = None,
) -> Path:
    """Exclusively create the selected config with owner-only permissions."""
    home = home if home is not None else Path.home()
    destination = config_path(env, tool=tool, home=home, selected=selected)
    document = _document(initial_state_dir(env, home, tool), home)
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ConfigAlreadyExistsError(destination) from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(document)
    return destination
