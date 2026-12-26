#!/usr/bin/env python3
# Imported by compute_ops.core.volume_release to word its one question.
"""The question claims nothing beyond the volumes which were seen."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.providers.base.verified_account import RESTRICTED_KEY_WARNING

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId


def describe_volume_release(
    attempt: Attempt, listed: str, candidate: ResourceId | None
) -> str:
    """Return the summary shown before a volume ``attempt`` is released.

    ``listed`` words the volumes without a record and ``candidate`` is the saved
    unproven ID, which is not listed.
    """
    saved = ""
    if candidate is not None:
        name = qualified(candidate)
        saved = f"Its saved unproven ID, volume {name}, is not listed.\n"
    console = f"{attempt.provider.capitalize()} console"
    return (
        f"Release {attempt.status.value} volume creation attempt "
        f"{attempt.attempt_id} (label {attempt.label}).\n{saved}{listed}\n"
        f"Check your volumes in the {console} before agreeing. The volume may still "
        f"exist, or appear later, and bill. Nothing is destroyed.\n"
        f"{RESTRICTED_KEY_WARNING}"
    )
