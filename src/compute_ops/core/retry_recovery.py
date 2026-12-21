#!/usr/bin/env python3
# Carry a recovery's limits, reporting and waiting as one value.
"""How transient failures are recovered from, carried as one value.

The limits, the reporting and the waiting always travel together --- every call
that recovers needs all three --- so they are one thing rather than three
arguments threaded through every function that passes them along.

The waiting and the reporting are ordinary arguments with sensible defaults, so
that a test can supply a clock that does not really sleep and a reporter that
collects what would have been printed.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.retry_reporting import RetryNotice, report_to_stderr

if TYPE_CHECKING:
    from compute_ops.core.config_schema import RetryConfig

RetryReporter = Callable[[RetryNotice], None]
Sleeper = Callable[[float], None]


@dataclass(frozen=True)
class Recovery:
    """The limits recovery obeys, and how it reports and waits."""

    policy: RetryConfig
    report: RetryReporter = report_to_stderr
    sleep: Sleeper = time.sleep
