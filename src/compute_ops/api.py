#!/usr/bin/env python3
# Import compute_ops.api and use open_vast_session as a context manager.
"""Open the supported provider session.

Only Vast is configured. A session owns its network connections and closes
them on exit; it performs no provider call by itself. Pass it to the
operations in ``compute_ops.lifecycle``, ``compute_ops.maintenance`` and
``compute_ops.reports``.

Opening a session neither creates nor migrates a state area. Operations that
record anything need an area already bound to the proven account.

The state root may lead through symbolic links. Opening finds its real location
once, and the session works only there.

The library proves that account itself, with read-only calls made afresh each
time it is needed. Only personal accounts are supported: a team key, or any key
that cannot be shown to belong to a personal account, is refused. A failed read
while proving may be raised as ``VastApiError`` (``compute_ops.types``) by the
operations on a session; reports and restorations record it instead.
"""

from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.api_types import LocalState, VastSession
from compute_ops.core.config_schema import RetryConfig
from compute_ops.core.retry_recovery import Recovery
from compute_ops.core.retry_reporting import RetryNotice, report_to_stderr
from compute_ops.core.state.state_root import real_root
from compute_ops.core.state_access import Clock
from compute_ops.providers.vast.account_access import personal_account_verifier
from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.vast_client import VastClient

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

__all__ = [
    "Clock",
    "LocalState",
    "RetryConfig",
    "RetryNotice",
    "VastSession",
    "open_vast_session",
]


@contextmanager
def open_vast_session(
    api_key: str,
    local: LocalState,
    retry: RetryConfig,
    notices: Callable[[RetryNotice], None] = report_to_stderr,
) -> Iterator[VastSession]:
    """Yield a session over one API key; a blank key is refused at once.

    ``retry`` bounds how transient provider failures are waited out and
    ``notices`` is told about each wait, on standard error by default. A state
    root with ``..``, a broken or looping link or a non-directory raises
    ``StateError`` (``compute_ops.types``).
    """
    local = replace(local, root=real_root(local.root))
    with open_transport() as transport:
        client = VastClient(transport, api_key, Recovery(retry, notices))
        yield VastSession(client, personal_account_verifier(local.clock), local)
