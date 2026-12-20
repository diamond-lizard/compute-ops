#!/usr/bin/env python3
# Aggregate independent configuration, SSH key, and provider setup diagnostics.
"""Read only viable provider scopes and never open local state for setup."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.check_results import (
    CONFIGURATION,
    SSH_KEY,
    failed,
    not_attempted,
    passed,
)
from compute_ops.core.credential_errors import CredentialError
from compute_ops.core.setup_probe import held_checks, probe_provider
from compute_ops.providers.base.key_registration import key_material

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
    """Inject a local key reader and a scoped opener per installed provider."""

    read_key: Callable[[Path], str]
    providers: Mapping[
        str, Callable[[ReadAccess], AbstractContextManager[SetupProvider]]
    ]


def _local_key(
    config: SetupInputs, services: SetupDependencies
) -> tuple[CheckResult, str | None]:
    if config.key_path is None:
        return not_attempted(SSH_KEY, "ssh_private_key_path is not usable"), None
    try:
        key = services.read_key(config.key_path)
    except OSError, UnicodeError:
        return failed(SSH_KEY, "the configured SSH key pair cannot be read"), None
    try:
        material = key_material(key)
    except ValueError:
        return failed(
            SSH_KEY, "ssh_private_key_path companion is not an OpenSSH public key"
        ), None
    return passed(
        SSH_KEY, "the configured key and its public companion are readable"
    ), material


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
    key_check, key = _local_key(config, services)
    checks = [result, key_check]
    for name in config.providers:
        checks.extend(_provider(name, config, services, key, command))
    return checks
