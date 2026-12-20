"""Configuration, local key and provider checks report independent outcomes."""

from typing import TYPE_CHECKING

from compute_ops.config.location import config_path
from compute_ops.config.resolve import load_inputs
from compute_ops.config.setup_inputs import resolve_setup
from compute_ops.core.check_results import (
    CONFIGURATION,
    SSH_KEY,
    CheckResult,
    failed,
    held_provider_checks,
    not_attempted,
    passed,
)
from compute_ops.core.config_errors import ConfigError
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.credentials import read_api_key
from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.setup_provider_probe import (
    SetupServices,
    check_vast_access,
)
from compute_ops.providers.vast.ssh_access import (
    SshKeyUnusableError,
    check_private_key,
    read_public_key,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from compute_ops.core.tool_identity import ToolIdentity


def _ssh_probe(key_path: Path | None) -> tuple[CheckResult, str | None]:
    if key_path is None:
        return not_attempted(SSH_KEY, "ssh_private_key_path is not usable"), None
    try:
        check_private_key(key_path)
        public_key = read_public_key(key_path)
    except SshKeyUnusableError, UnicodeError:
        return failed(
            SSH_KEY, "ssh_private_key_path or its companion public key cannot be read"
        ), None
    return passed(
        SSH_KEY, "the configured key and its public companion are readable"
    ), public_key


def run_checks(
    env: Mapping[str, str],
    *,
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY,
    selected: Path | None = None,
    services: SetupServices | None = None,
) -> list[CheckResult]:
    """Parse one selected file and run the viable read-only checks independently."""
    try:
        path = config_path(env, tool=tool, selected=selected)
        config = resolve_setup(load_inputs(path, {}, tool=tool))
    except ConfigError as error:
        reason = "no usable configuration file"
        return [
            failed(CONFIGURATION, str(error)),
            not_attempted(SSH_KEY, reason),
            *held_provider_checks(reason),
        ]
    detail = "; ".join(map(str, config.errors))
    outcome = (
        failed(CONFIGURATION, detail)
        if detail
        else passed(CONFIGURATION, "settings are usable")
    )
    ssh, public_key = _ssh_probe(config.key_path)
    access = config.accesses.get("vast")
    if access is None:
        return [outcome, ssh, *held_provider_checks("no usable Vast access settings")]
    if services is None:
        services = SetupServices(read_api_key, open_transport)
    return [
        outcome,
        ssh,
        *check_vast_access(
            access,
            public_key,
            services,
            setup_command=f"{tool.command_name} setup-check",
        ),
    ]
