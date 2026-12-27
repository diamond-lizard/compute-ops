#!/usr/bin/env python3
# Aggregate independent configuration, SSH key, and provider setup diagnostics.
"""Read only viable provider scopes; local state is left to an injected check."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.check_results import CONFIGURATION, failed, passed
from compute_ops.core.credential_errors import CredentialError
from compute_ops.core.setup_local import key_check, state_checks
from compute_ops.core.setup_probe import held_checks, probe_provider

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.config.read_access import ReadAccess
    from compute_ops.config.setup_inputs import SetupInputs
    from compute_ops.core.check_results import CheckResult
    from compute_ops.core.setup_probe import SetupProvider


@dataclass(frozen=True, slots=True)
class SetupDependencies:
    """Inject a local key reader and a scoped opener per installed provider.

    ``check_state`` reports on the configured state directory; without it the
    listing has no such line.
    """

    read_key: Callable[[Path], str]
    providers: Mapping[
        str, Callable[[ReadAccess], AbstractContextManager[SetupProvider]]
    ]
    check_state: Callable[[Path], CheckResult] | None = None


def _provider(
    name: str,
    config: SetupInputs,
    services: SetupDependencies,
    key: str | None,
    command: str,
) -> list[CheckResult]:
    access = config.accesses.get(name)
    opener = services.providers.get(name)
    if opener is None or access is None:
        return held_checks(name, "no usable provider access settings")
    try:
        with opener(access) as provider:
            reason = "configured provider does not match the opened provider"
            return (
                probe_provider(provider, key, command)
                if provider.name == name
                else held_checks(name, reason, access_failed=True)
            )
    except CredentialError:
        reason = f"could not read the credential configured under providers.{name}"
    return held_checks(name, reason, access_failed=True)


def run_setup(
    config: SetupInputs, services: SetupDependencies, *, command: str
) -> list[CheckResult]:
    """Aggregate configuration problems and all viable read-only checks."""
    detail = "; ".join(map(str, config.errors))
    result = (
        failed(CONFIGURATION, detail)
        if detail
        else passed(CONFIGURATION, "settings are usable")
    )
    key_line, key = key_check(config.key_path, services.read_key)
    state_lines = state_checks(config.state_dir, services.check_state)
    checks = [result, key_line, *state_lines]
    for name in config.providers:
        checks.extend(_provider(name, config, services, key, command))
    return checks
