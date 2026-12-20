"""Tests for keeping the vast.ai API key out of everything this project says."""

from compute_ops.core.redaction import (
    REDACTED,
    redact_headers,
    redact_secret,
    summarise,
)

API_KEY = "not-a-real-key-0123456789"


def test_the_header_carrying_the_key_is_never_shown() -> None:
    headers = {"Authorization": f"Bearer {API_KEY}", "Accept": "application/json"}
    redacted = redact_headers(headers)
    assert redacted["Authorization"] == REDACTED
    assert redacted["Accept"] == "application/json"


def test_a_header_is_recognised_however_it_was_capitalised() -> None:
    assert redact_headers({"authorization": "Bearer x"})["authorization"] == REDACTED


def test_the_key_is_removed_wherever_it_appears_in_text() -> None:
    text = f"POST failed with key={API_KEY} in the message"
    assert API_KEY not in redact_secret(text, API_KEY)
    assert REDACTED in redact_secret(text, API_KEY)


def test_a_blank_secret_does_not_redact_everything() -> None:
    assert redact_secret("nothing secret here", "   ") == "nothing secret here"


def test_a_long_answer_is_shortened_before_it_is_quoted() -> None:
    summary = summarise("x" * 900, API_KEY)
    assert summary.endswith("...")
    assert len(summary) == 503


def test_a_key_in_a_long_answer_is_removed_before_shortening() -> None:
    assert API_KEY not in summarise(f"{API_KEY} " * 60, API_KEY)
