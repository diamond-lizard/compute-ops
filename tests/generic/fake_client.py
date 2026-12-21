"""Building a vast.ai client that answers from a script rather than a network.

Shared by every test that needs a client, so that none of them has to know how
recovery is wired together, and none of them ever really waits.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.config_schema import RetryConfig
from compute_ops.core.retry_recovery import Recovery
from compute_ops.providers.vast.vast_client import VastClient

if TYPE_CHECKING:
    from compute_ops.core.retry_reporting import RetryNotice
    from compute_ops.providers.vast.http_transport import HttpTransport

API_KEY = "not-a-real-key-0123456789"
POLICY = RetryConfig(initial_backoff_seconds=1, max_backoff_seconds=4, max_attempts=3)


@dataclass(frozen=True)
class RecordedRecovery:
    """Recovery that remembers what it would have said and how long it waited."""

    recovery: Recovery
    notices: list[RetryNotice]
    waits: list[float]


def recording_recovery(max_attempts: int = 4) -> RecordedRecovery:
    """Return recovery that records rather than printing, and never really waits."""
    notices: list[RetryNotice] = []
    waits: list[float] = []
    policy = RetryConfig(
        initial_backoff_seconds=2,
        max_backoff_seconds=10,
        max_attempts=max_attempts,
    )
    plan = Recovery(policy, notices.append, waits.append)
    return RecordedRecovery(plan, notices, waits)


def quiet_recovery() -> Recovery:
    """Return recovery that neither prints anything nor really waits."""
    return Recovery(POLICY, lambda _: None, lambda _: None)


def scripted_client(transport: HttpTransport, key: str = API_KEY) -> VastClient:
    """Return a client answering through any transport the test supplies."""
    return VastClient(transport, key, quiet_recovery())
