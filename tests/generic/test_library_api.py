#!/usr/bin/env python3
# Check how a supported session is opened and what its account proof is asked.
"""Nothing here reaches the provider: each call stops before the first request."""

from itertools import count
from typing import TYPE_CHECKING

import pytest
from library_api_support import answering

from compute_ops import ResourceId, ResourceKind
from compute_ops.api import LocalState, RetryConfig, open_vast_session
from compute_ops.api_inputs import AdoptRequest
from compute_ops.lifecycle import adopt
from compute_ops.types import VastApiError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

RETRY = RetryConfig(initial_backoff_seconds=1, max_backoff_seconds=1, max_attempts=1)
NINE = AdoptRequest(ResourceKind.INSTANCE, ResourceId("vast", "9"))


class Stop(Exception):  # noqa: N818
    """The scripted owner proof ends the operation before any provider read."""


def test_a_blank_key_is_refused_when_the_session_is_opened(
    installed_site: Site,
) -> None:
    local = LocalState(installed_site.access.root, count(1).__next__)
    opened = open_vast_session("  ", lambda _: None, local, RETRY)
    with pytest.raises(VastApiError), opened:
        pytest.fail("a session opened without a key")


def test_owner_proof_is_asked_about_the_key_the_session_sends(
    installed_site: Site,
) -> None:
    asked: list[str] = []

    def prove(key: str) -> None:
        asked.append(key)
        raise Stop

    local = LocalState(installed_site.access.root, count(1).__next__)
    opened = open_vast_session("not-a-real-key", prove, local, RETRY)
    with opened as session, pytest.raises(Stop):
        adopt(session, NINE, answering("yes"))
    assert asked == ["not-a-real-key"]
