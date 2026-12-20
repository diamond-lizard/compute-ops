"""Tests for the rules recovery obeys, and for what it tells the operator."""

from compute_ops.core.config_schema import RetryConfig
from compute_ops.core.retry_reporting import RetryNotice, format_notice
from compute_ops.providers.vast.retry_rules import backoff_seconds


def test_waits_grow_but_never_pass_their_firm_ceiling() -> None:
    policy = RetryConfig(
        initial_backoff_seconds=2,
        max_backoff_seconds=10,
        max_attempts=9,
    )
    grown = [backoff_seconds(attempt, policy) for attempt in range(1, 7)]
    assert grown == [2.0, 4.0, 8.0, 10.0, 10.0, 10.0]


def test_a_single_wait_never_exceeds_the_ceiling_however_long_it_goes_on() -> None:
    policy = RetryConfig(
        initial_backoff_seconds=5,
        max_backoff_seconds=60,
        max_attempts=50,
    )
    assert backoff_seconds(40, policy) == 60.0


def test_every_retry_says_what_it_is_waiting_for_and_why() -> None:
    notice = RetryNotice("search offers", 2, 6, 4.0, "rate limit", "slow down")
    printed = format_notice(notice)
    assert "search offers" in printed
    assert "attempt 2 of 6" in printed
    assert "rate limit" in printed
    assert "waiting 4s" in printed
