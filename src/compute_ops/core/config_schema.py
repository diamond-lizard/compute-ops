"""Runtime retry policy supplied by the calling operation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RetryConfig:
    """How a transient provider failure is waited out and eventually given up on."""

    initial_backoff_seconds: int
    max_backoff_seconds: int
    max_attempts: int
