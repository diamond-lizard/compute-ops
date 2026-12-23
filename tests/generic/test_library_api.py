#!/usr/bin/env python3
# Check how a supported session is opened and what its account proof is asked.
"""Opening a session reaches no provider and refuses a blank key."""

from itertools import count
from typing import TYPE_CHECKING

import pytest

from compute_ops.api import LocalState, RetryConfig, open_vast_session
from compute_ops.types import VastApiError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

RETRY = RetryConfig(initial_backoff_seconds=1, max_backoff_seconds=1, max_attempts=1)


def test_a_blank_key_is_refused_when_the_session_is_opened(
    installed_site: Site,
) -> None:
    local = LocalState(installed_site.access.root, count(1).__next__)
    opened = open_vast_session("  ", local, RETRY)
    with pytest.raises(VastApiError), opened:
        pytest.fail("a session opened without a key")
