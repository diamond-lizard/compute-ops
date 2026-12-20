"""Use a single parsed config and a scoped read-only Vast session."""

from functools import partial
from typing import TYPE_CHECKING

from compute_ops.config.location import config_path
from compute_ops.config.resolve import load_inputs
from compute_ops.config.setup_inputs import resolve_setup
from compute_ops.core.check_results import CONFIGURATION, SSH_KEY, failed, not_attempted
from compute_ops.core.config_errors import ConfigError
from compute_ops.core.setup import SetupDependencies, run_setup
from compute_ops.core.setup_probe import held_checks
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.credentials import read_api_key
from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.setup_provider_probe import (
    SetupServices,
    open_vast_setup,
)
from compute_ops.providers.vast.ssh_access import (
    SshKeyUnusableError,
    check_private_key,
    read_public_key,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from compute_ops.core.check_results import CheckResult
    from compute_ops.core.tool_identity import ToolIdentity


def _read_key(path: Path) -> str:
    try:
        check_private_key(path)
        return read_public_key(path)
    except SshKeyUnusableError:
        message = "the configured SSH key pair cannot be read"
        raise OSError(message) from None


def run_checks(
    env: Mapping[str, str],
    *,
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY,
    selected: Path | None = None,
    services: SetupServices | None = None,
) -> list[CheckResult]:
    """Parse one config, then check every viable scope without mutating state."""
    try:
        path = config_path(env, tool=tool, selected=selected)
        inputs = resolve_setup(load_inputs(path, {}, tool=tool))
    except ConfigError as error:
        reason = "no usable configuration file"
        return [
            failed(CONFIGURATION, str(error)),
            not_attempted(SSH_KEY, reason),
            *held_checks("vast", reason),
        ]
    vast = (
        services
        if services is not None
        else SetupServices(read_api_key, open_transport)
    )
    dependencies = SetupDependencies(
        _read_key, {"vast": partial(open_vast_setup, vast)}
    )
    return run_setup(inputs, dependencies, command=f"{tool.command_name} setup-check")
