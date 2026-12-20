#!/usr/bin/env python3
# Run independent read-only setup probes through one authenticated Vast client.
"""Credentials and network access are supplied at the setup composition edge."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.check_results import (
    API_KEY,
    KEY_REGISTRATION,
    VAST_AI,
    failed,
    not_attempted,
    passed,
)
from compute_ops.core.credential_errors import CredentialError
from compute_ops.core.recovery import Recovery
from compute_ops.providers.vast.account_evidence import has_registered_key
from compute_ops.providers.vast.offer_query import Requirement
from compute_ops.providers.vast.offer_search import find_offers
from compute_ops.providers.vast.vast_client import VastClient
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractContextManager

    from compute_ops.config.read_access import ReadAccess
    from compute_ops.core.check_results import CheckResult
    from compute_ops.providers.vast.http_transport import HttpTransport


_PROBE_REQUIREMENT = Requirement(gpu_count=1, gpu_ram_gb=0.1, disk_gb=10)


@dataclass(frozen=True, slots=True)
class SetupServices:
    """The two external dependencies for running the selected provider probe."""

    read_key: Callable[[str], str]
    transport: Callable[[], AbstractContextManager[HttpTransport]]


def _search(client: VastClient) -> CheckResult:
    try:
        offers = find_offers(client, _PROBE_REQUIREMENT)
    except VastApiError:
        return failed(VAST_AI, "a read-only offer search failed")
    return passed(VAST_AI, f"read-only offer search returned {len(offers)} offers")


def _registration(
    client: VastClient, public_key: str | None, setup_command: str
) -> CheckResult:
    if public_key is None:
        return not_attempted(KEY_REGISTRATION, "no readable configured SSH public key")
    try:
        found = has_registered_key(client, public_key)
    except VastApiError, ValueError:
        message = f"registration could not be verified; retry {setup_command}"
        return failed(KEY_REGISTRATION, message)
    if not found:
        message = f"key not registered; register it with Vast and rerun {setup_command}"
        return failed(KEY_REGISTRATION, message)
    return passed(
        KEY_REGISTRATION, "the configured key is registered on the authenticated user"
    )


def check_vast_access(
    access: ReadAccess,
    public_key: str | None,
    services: SetupServices,
    *,
    setup_command: str,
) -> list[CheckResult]:
    """Search and check registration independently without administering keys."""
    try:
        key = services.read_key(access.pass_entry)
    except CredentialError:
        return [
            failed(
                API_KEY,
                "could not read credentials for providers.vast.api_key_pass_entry",
            ),
            not_attempted(VAST_AI, "no usable Vast credential"),
            not_attempted(KEY_REGISTRATION, "no usable Vast credential"),
        ]
    with services.transport() as transport:
        client = VastClient(transport, key, Recovery(access.retry))
        return [
            passed(API_KEY, "Vast credential was read"),
            _search(client),
            _registration(client, public_key, setup_command),
        ]
