#!/usr/bin/env python3
# A pytest plugin of the held Ctrl-C tests; no module imports it.
"""No handler is installed here; one a failed test left behind is taken away."""

import signal
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture
def default_sigint() -> Iterator[None]:
    """Require Python's handler, as a command has it, and see that it comes back."""
    handler = signal.default_int_handler
    assert signal.getsignal(signal.SIGINT) is handler, "needs Python's handler"
    yield
    left = signal.signal(signal.SIGINT, handler)  # a failed test must not leak one
    assert left is handler, "a SIGINT handler was left installed"
