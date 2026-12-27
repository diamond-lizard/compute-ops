#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_run to read the settings restoration needs.
"""Only state_dir and Vast read access are consulted; neither selects a mode."""

from typing import TYPE_CHECKING, cast

from compute_ops.api import LocalState
from compute_ops.config.location import config_path
from compute_ops.config.resolve import load_inputs
from compute_ops.config.state_inputs import resolve_state
from compute_ops.config.state_selection import StateOperation, StateRequest
from compute_ops.core.state.state_root import real_root
from compute_ops.providers.vast.report_inventory import PROVIDER
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.cli.restore_host import RestoreHost
    from compute_ops.config.provider_reads import ProviderReads


def restore_settings(
    host: RestoreHost, config_file: Path | None, *, resuming: bool
) -> tuple[LocalState, ProviderReads, Path]:
    """Return the state area, the provider read access and the configured path.

    The state area is at the real location of the configured path; the read
    access is usable or failed.
    """
    inputs = load_inputs(config_path(host.env, selected=config_file), {})
    operation = (
        StateOperation.RESTORE_RESUME if resuming else StateOperation.RESTORE_FROM
    )
    request = StateRequest(operation, evidenced_providers=(PROVIDER,))
    found = resolve_state(inputs, request)
    reads = cast("ProviderReads", found.reads)
    try:
        root = real_root(found.state_dir)
    except StateError as error:
        message = f"{error}; nothing was changed"
        raise StateError(message) from error
    return LocalState(root, host.clock), reads, found.state_dir
