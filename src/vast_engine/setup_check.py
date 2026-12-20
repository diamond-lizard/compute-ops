"""Check config, credentials, SSH key readability and a read-only offer search."""

from typing import TYPE_CHECKING

from vast_engine.check_results import (
    API_KEY,
    CONFIGURATION,
    SSH_KEY,
    VAST_AI,
    CheckResult,
    failed,
    not_attempted,
    passed,
)
from vast_engine.config_build import build_generic_config
from vast_engine.config_errors import ConfigError
from vast_engine.config_file import config_path
from vast_engine.config_reader import read_config_file
from vast_engine.credential_errors import CredentialError
from vast_engine.credentials import read_api_key
from vast_engine.offer_query import Requirement
from vast_engine.offer_search import find_offers
from vast_engine.recovery import Recovery
from vast_engine.ssh_access import SshKeyUnusableError, check_private_key
from vast_engine.tool_identity import DEFAULT_TOOL_IDENTITY
from vast_engine.urllib_transport import UrllibTransport
from vast_engine.vast_client import VastClient
from vast_engine.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from vast_engine.config_schema import GenericConfig
    from vast_engine.tool_identity import ToolIdentity

PROBE_REQUIREMENT = Requirement(gpu_count=1, gpu_ram_gb=0.1, disk_gb=10)
_NO_CONFIGURATION = "held back: there is no usable configuration"
_NO_KEY = "held back: no API key was obtained"


def run_checks(
    env: Mapping[str, str], *, tool: ToolIdentity = DEFAULT_TOOL_IDENTITY
) -> list[CheckResult]:
    """Run all four checks in order, holding back whatever lacks its input."""
    try:
        path = config_path(env, tool=tool)
        config = build_generic_config(read_config_file(path, tool=tool))
    except ConfigError as error:
        return [
            failed(CONFIGURATION, str(error)),
            not_attempted(API_KEY, _NO_CONFIGURATION),
            not_attempted(SSH_KEY, _NO_CONFIGURATION),
            not_attempted(VAST_AI, _NO_CONFIGURATION),
        ]
    key: str | None = None
    try:
        key = read_api_key(config.vast_api_key_pass_entry)
    except CredentialError as error:
        key_report = failed(API_KEY, str(error))
    else:
        key_report = passed(
            API_KEY,
            f"the API key was read from pass entry '{config.vast_api_key_pass_entry}'",
        )
    probe = (
        check_vast_ai(config, key)
        if key is not None
        else not_attempted(VAST_AI, _NO_KEY)
    )
    return [
        passed(
            CONFIGURATION,
            "the file exists and every setting is present and usable",
        ),
        key_report,
        _ssh_result(config),
        probe,
    ]


def _ssh_result(config: GenericConfig) -> CheckResult:
    """Confirm the configured private key can be read, and say so."""
    try:
        path = check_private_key(config.ssh_private_key_path)
    except SshKeyUnusableError as error:
        return failed(SSH_KEY, str(error))
    return passed(SSH_KEY, f"the private key at {path} is readable")


def check_vast_ai(config: GenericConfig, api_key: str) -> CheckResult:
    """Ask vast.ai for a free offer search, proving the credential answers."""
    client = VastClient(UrllibTransport(), api_key, Recovery(config.retry))
    try:
        found = find_offers(client, PROBE_REQUIREMENT)
    except VastApiError as error:
        return failed(VAST_AI, f"no answer to a free offer search: {error}")
    return passed(VAST_AI, f"vast.ai answered an offer search ({len(found)} offers)")
