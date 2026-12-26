#!/usr/bin/env python3
# Imported by the setup CLI tests: the real command over a fake account.
"""Only the credential store and provider wire are fakes."""

import json
from base64 import b64encode
from contextlib import contextmanager
from typing import TYPE_CHECKING

from cli_search_support import GPU, READ
from cli_search_wire import BUNDLES, OFFER
from click.testing import CliRunner
from fake_transport import ok

from compute_ops.cli.marketplace import Host
from compute_ops.cli.setup_check import setup_check_command
from compute_ops.core.clock import utc_microseconds
from compute_ops.providers.vast.account_access import personal_account_verifier
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from click.testing import Result

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

PUBLIC = "ssh-ed25519 " + b64encode(b"\x00\x00\x00\x0bssh-ed25519" + bytes(36)).decode()


class Account:
    """Answer the read routes a setup check uses and remember each request."""

    requests: list[HttpRequest]
    registered: bool
    team: int | None
    rights: str = '{"instance_read": {}}'

    def __init__(self, *, registered: bool = True, team: int | None = None) -> None:
        """Start with no request seen and, by default, the key registered."""
        self.requests = []
        self.registered, self.team = registered, team

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the marketplace, user and key reads."""
        self.requests.append(request)
        if request.url.endswith(BUNDLES[1]):
            return ok(json.dumps({"offers": [OFFER]}))
        if request.url.endswith("/users/current/"):
            return ok(f'{{"id": 4, "key_id": 7, "rights": {{"api": {self.rights}}}}}')
        if request.url.endswith("/auth/apikeys/"):
            row = {"id": 7, "user_id": 4, "team_id": self.team}
            return ok(json.dumps({"apikeys": [row]}))
        keys = [{"user_id": 4, "public_key": PUBLIC}] if self.registered else []
        return ok(json.dumps(keys))


def harmless_key(_entry: str) -> str:
    return "not-a-real-key"


def run(
    path: Path, account: Account, read_key: Callable[[str], str] = harmless_key
) -> Result:
    @contextmanager
    def transport() -> Iterator[Account]:
        yield account

    verify = personal_account_verifier(utc_microseconds)
    services = SetupServices(read_key, transport, verify)
    command = setup_check_command(lambda: Host({}, services))
    return CliRunner().invoke(command, ["--config-file", str(path)])


def settings(folder: Path) -> dict[str, object]:
    key = folder / "id"
    key.write_text("private")
    key.with_name("id.pub").write_text(PUBLIC)
    waits = {
        "readiness_timeout_seconds": 600,
        "mount_timeout_seconds": 120,
        "status_check_interval_seconds": 10,
        "unclear_outcome_wait_seconds": 60,
        "lock_wait_seconds": 30,
        "cleanup_destroy_attempts": 3,
        "cleanup_destroy_wait_seconds": 30,
        "charges_lookback_days": 30,
    }
    return {
        **READ,
        **GPU,
        **waits,
        "state_dir": str(folder / "state"),
        "ssh_private_key_path": str(key),
        "image": "image",
        "mount_path": "/data",
        "new_volume_gb": 8,
    }
