"""How a bounded wait is timed, paced and reported.

Kept as one value because these always travel together, and because a test needs
to supply all of them at once: a clock that does not really pass, a sleep that
does not really wait, and a progress display that draws nothing.

The pacing is deliberate and separate from the timeout: checking as fast as
possible would make vast.ai's rate limits far more likely, and a rate limit
during a wait is exactly when it helps least.
"""

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.progress_preference import ProgressPreference

if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True)
class Waiting:
    """How long to wait at most, how often to look, and how to say so."""

    timeout_seconds: float
    interval_seconds: float
    progress: ProgressPreference = field(default_factory=ProgressPreference)
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
