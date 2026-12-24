"""Describe irreversible resource loss before asking for confirmation.

Callers may report work that could be interrupted. The warning informs
consent; it does not override the operator's decision.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_recovery_preview import REPEAT_HERE, progress_lines
from compute_ops.providers.base.verified_account import RESTRICTED_KEY_WARNING

if TYPE_CHECKING:
    from compute_ops.core.preview_record import Recorded
    from compute_ops.core.state.transactions import Stamp

RunningWork = Callable[[int], tuple[str, ...]]

UNCLAIMED = "(not recorded in this state area)"

CLOSES_PENDING = (
    "it is not listed for this API key; agreeing closes the deletion left "
    f"pending for it, and nothing is sent. {RESTRICTED_KEY_WARNING}"
)

CLOSES_ACKNOWLEDGED = (
    "the provider acknowledged an earlier delete and no longer lists it for this "
    "API key; agreeing records it as deleted, and nothing is sent. "
    f"{RESTRICTED_KEY_WARNING}"
)

RESUMES_LATER = (
    "A later rental resumes this deletion automatically, without asking again, "
    "if this run is cut short before it finishes."
)


@dataclass(frozen=True)
class DestructionPreview:
    """One resource, described as it stands at the moment of asking.

    ``read`` is the recorded state the preview was built from: its stamp, the
    qualified target and account it was read for, the label and accepted terms
    shown, and any pending deletion. A preview built without one cannot
    authorise a destruction. ``absent`` says the account did not list the
    target when it was shown, so that agreeing only closes the pending
    deletion recorded for it and sends nothing. ``unlisted`` says the target is
    an instance which was not listed but was never shown, or has a failed
    rental's delete still owed: agreeing sends its delete anyway.
    ``acknowledged`` says an absent target's delete was acknowledged earlier:
    agreeing records it as deleted.
    """

    what: str
    label: str
    detail: str
    work_in_progress: tuple[str, ...] = ()
    read: Recorded | None = None
    absent: bool = False
    unlisted: bool = False
    acknowledged: bool = False

    @property
    def recovery(self) -> Stamp | None:
        """Return the pending restoration recovery the preview was read against."""
        return None if self.read is None else self.read.recovery


def describe_preview(preview: DestructionPreview) -> str:
    """Return the whole summary shown before destroying something."""
    heading = f"About to destroy {preview.what}."
    if preview.label != UNCLAIMED:
        heading = f"About to destroy {preview.what} (label {preview.label})."
    lines = [
        heading,
        f"  {preview.detail}",
        "  This cannot be undone, and nothing on it can be recovered afterwards.",
    ]
    if preview.read is not None:
        seen = preview.read
        qualified = f"{seen.identity.provider}:{seen.identity.native_id}"
        lines.append(f"  Target: {seen.kind.value} {qualified}")
        lines.extend(progress_lines(seen.progress))
    lines.extend(
        f"  Work that may be interrupted: {item}" for item in preview.work_in_progress
    )
    if not preview.acknowledged:
        later = RESUMES_LATER if preview.recovery is None else REPEAT_HERE
        lines.append(f"  {later}")
    return "\n".join(lines)
