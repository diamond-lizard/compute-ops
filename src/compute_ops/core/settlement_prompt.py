#!/usr/bin/env python3
# Imported by compute_ops.core.settle_attempt to word its one question.
"""Say what releasing an unresolved attempt means and what risk remains."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.dismissal import fresh_volume

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.candidate_evidence import CandidateStands
    from compute_ops.core.settlement_refusals import CandidateStandsError
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId


def question(
    root: Path,
    attempt: Attempt,
    held: CandidateStandsError | None,
    command: str,
    warning: str,
) -> tuple[str, str | None]:
    """Return the summary to show, and the line about a volume a dismissal keeps.

    ``warning`` says what the API key may hide, or is empty.
    """
    volume = fresh_volume(root, attempt.attempt_id)
    if held is None:
        new = None if volume is None else volume[0]
        return describe_release(attempt, new, warning), None
    kept = None
    if volume is not None:
        kept = kept_volume(volume[0], command, unsettled=volume[1])
    return describe_dismissal(attempt, held.stands, kept, warning), kept


def kept_volume(volume: ResourceId, command: str, *, unsettled: bool) -> str:
    """Say that a dismissed attempt's fresh volume is kept, and how to delete it."""
    name = qualified(volume)
    earlier = ". An earlier delete request may still take effect" if unsettled else ""
    return (
        f"Volume {name} is kept. Once you have checked that nothing uses it, "
        f"delete it with `{command} destroy-volume {name}`{earlier}"
    )


def describe_dismissal(
    attempt: Attempt, stands: CandidateStands, kept: str | None, warning: str
) -> str:
    """Return the summary shown before a candidate is dismissed with a release.

    ``kept`` is the line about a fresh volume, if the attempt has one.
    """
    kind, provider = attempt.quote.kind.value, attempt.provider.capitalize()
    name = f"{stands.kind.value} {qualified(stands.candidate)}"
    linked = "" if kept is None else f"{kept}.\n"
    return (
        f"Release {attempt.status.value} rental attempt {attempt.attempt_id} "
        f"(label {attempt.label}) and dismiss its {stands.describe()}.\n"
        f"Check the {provider} console for {name} before agreeing. Answering yes "
        f"means that {name} does not belong to this rental. If that is wrong, an "
        f"instance that is not tracked may keep running and billing.\n"
        f"No {kind} is listed with the label now, but the create request may still "
        f"succeed later and bill. The candidate ID stays on record. Nothing is "
        f"destroyed.\n{linked}{warning}"
    ).rstrip()


def describe_release(attempt: Attempt, volume: ResourceId | None, warning: str) -> str:
    """Return the summary shown before an instance ``attempt`` is released.

    ``volume`` is the rental's own new volume, whose cleanup the release frees.
    """
    kind, destroyed = attempt.quote.kind.value, "Nothing is destroyed."
    if volume is not None:
        destroyed = (
            "Nothing is destroyed now, but a later rental may automatically delete "
            f"this rental's new volume {qualified(volume)}."
        )
    return (
        f"Release {attempt.status.value} rental attempt {attempt.attempt_id} "
        f"(label {attempt.label}). {attempt.provider} lists no such {kind} now, "
        f"but its request may still succeed later and bill. {destroyed} "
        f"{warning}"
    ).rstrip()
