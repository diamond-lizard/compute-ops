#!/usr/bin/env python3
# Imported by the setup registration tests: one scripted SSH key listing.
"""Only the key listing differs from the ordinary fake account."""

import json
from typing import TYPE_CHECKING

from cli_setup_support import PUBLIC, Account, settings

from compute_ops.providers.vast.http_types import NetworkFailureError

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

LIVE_ROW: dict[str, object] = {"id": 11, "user_id": 4, "public_key": PUBLIC}
LIVE_ROW |= {"private_key": None, "default": False, "deleted_at": None}
LIVE_ROW |= {"created_at": "invented creation time"}


class KeyListing(Account):
    """An account whose SSH key listing gives one scripted answer."""

    def __init__(self, answer: Answer) -> None:
        """Keep the answer for the key listing only."""
        super().__init__()
        self.answer = answer

    def send(self, request: HttpRequest) -> HttpResponse:
        """Replace the key listing and leave every other read working."""
        if not request.url.endswith("/ssh/"):
            return super().send(request)
        self.requests.append(request)
        if isinstance(self.answer, NetworkFailureError):
            raise self.answer
        return self.answer


def written(folder: Path) -> Path:
    path = folder / "config.yml"
    path.write_text(json.dumps(settings(folder)))
    return path
