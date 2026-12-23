#!/usr/bin/env python3
# Imported by compute_ops.core.settle_attempt to word its one question.
"""Say what releasing an unresolved attempt means and what risk remains."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.verified_account import RESTRICTED_KEY_WARNING

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt


def describe_release(attempt: Attempt) -> str:
    """Return the summary shown before ``attempt`` is released."""
    kind = attempt.quote.kind.value
    return (
        f"Release {attempt.status.value} {kind} attempt {attempt.attempt_id} "
        f"(label {attempt.label}). {attempt.provider} lists no such {kind} now, "
        f"but its request may still succeed later and bill. Nothing is destroyed. "
        f"{RESTRICTED_KEY_WARNING}"
    )
