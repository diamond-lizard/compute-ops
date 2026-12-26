#!/usr/bin/env python3
# Imported by tests which run the real account verifier over a scripted wire.
"""Answer the two ownership reads as one account and delegate every other read."""

import json
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fake_transport import ok, refused, server_error

from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.account_access import personal_account_verifier
from compute_ops.providers.vast.http_types import HttpResponse, NetworkFailureError

if TYPE_CHECKING:
    from fake_transport import Answer

    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.http_transport import HttpTransport
    from compute_ops.providers.vast.http_types import HttpRequest

USERS, KEYS = "/api/v0/users/current/", "/api/v0/auth/apikeys/"
UNPROVEN = "could not be shown to belong to a personal account"
BOUND = VerifiedAccount("vast", "42", 1_700_000_000_000_000, sees_every_instance=True)
NO_RIGHTS = object()
LOST = NetworkFailureError("GET", "https://console.vast.ai" + USERS, "reset")
UNAVAILABLE: dict[str, tuple[dict[str, object], str]] = {
    "401": ({"failure": refused(401, "auth", "bad key")}, "answered 401"),
    "403": ({"failure": refused(403, "forbidden", "denied")}, "answered 403"),
    "5xx": ({"failure": server_error()}, "server error"),
    "lost": ({"failure": LOST}, "network failure"),
    "team-key": ({"team": 5}, UNPROVEN),
    "no-key-id": ({"key_id": None}, UNPROVEN),
}


def verifier() -> AccountVerifier:
    """Return the real verifier with a counting clock."""
    return personal_account_verifier(count(1).__next__)


@dataclass
class Owned:
    """A wire whose key is ``key_id`` of ``account``; fields may change midway."""

    inner: HttpTransport
    account: int = 42
    key_id: object = 7
    team: object = None
    rights: object = field(default_factory=lambda: {"api": {"instance_read": {}}})
    failure: Answer | None = None
    requests: list[HttpRequest] = field(default_factory=list)

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer ownership here, repeating a failure, and delegate the rest."""
        self.requests.append(request)
        path = urlsplit(request.url).path
        if path not in (USERS, KEYS):
            return self.inner.send(request)
        if isinstance(self.failure, NetworkFailureError):
            raise self.failure
        if self.failure is not None:
            return self.failure
        if path == USERS:
            return ok(json.dumps(self._user()))
        row = {"id": self.key_id, "user_id": self.account, "team_id": self.team}
        return ok(json.dumps({"apikeys": [row]}))

    def _user(self) -> dict[str, object]:
        user = {"id": self.account, "key_id": self.key_id, "rights": self.rights}
        return {key: value for key, value in user.items() if value is not NO_RIGHTS}

    @property
    def others(self) -> list[HttpRequest]:
        """Return every listing, lookup and mutation the wire was sent."""
        return [
            sent
            for sent in self.requests
            if urlsplit(sent.url).path not in (USERS, KEYS)
        ]
