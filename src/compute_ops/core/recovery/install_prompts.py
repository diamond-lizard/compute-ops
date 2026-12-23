#!/usr/bin/env python3
# Define the four separate decisions put to the caller; imported, never run.
"""Only a literal true answer consents; a missing answer is representable."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Final, Protocol

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_disclosure import InstallPreview


RESTORE_TEXT: Final = (
    "Installing replaces the local state with the snapshot, so newer local "
    "records may be lost. Provider actions cannot be undone and none is made. "
    "Consent also allows automatic return to normal operation after a clean "
    "assessment of this restoration, including on a later --resume."
)
UNCERTAINTY_TEXT: Final = (
    "The outgoing state could not be fully read. Evidence, and any recovery "
    "progress in it, may be permanently lost, and the provider inventory may "
    "not yet show billable resources that are still running. An account that "
    "cannot be read is not compared with the backup's, so confirm that the "
    "backup belongs to the account you intend."
)
ACCOUNT_TEXT: Final = (
    "Replacement removes the local management records only. Resources and "
    "charges on the outgoing account remain and are not managed afterwards."
)
PROGRESS_TEXT: Final = (
    "Replacement discards the recovery progress shown, including each "
    "intervening local decision. Provider actions cannot be undone. Use "
    "restore-state --resume to keep the progress."
)


@dataclass(frozen=True, slots=True, kw_only=True)
class RestorePrompt:
    """Ask to install the snapshot and discard only the superseded tree."""

    message: ClassVar[str] = RESTORE_TEXT
    preview: InstallPreview


@dataclass(frozen=True, slots=True, kw_only=True)
class UncertaintyPrompt:
    """Ask to proceed although outgoing exposure could not be inspected."""

    message: ClassVar[str] = UNCERTAINTY_TEXT
    preview: InstallPreview


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountPrompt:
    """Ask to leave the outgoing accounts for the snapshot's accounts."""

    message: ClassVar[str] = ACCOUNT_TEXT
    preview: InstallPreview


@dataclass(frozen=True, slots=True, kw_only=True)
class ProgressPrompt:
    """Ask to discard an incomplete recovery's progress."""

    message: ClassVar[str] = PROGRESS_TEXT
    preview: InstallPreview


class Prompter(Protocol):
    """Answer each decision; called with no writer, guard or database held."""

    def restore(self, prompt: RestorePrompt) -> bool | None:
        """Return exactly ``True`` to install."""
        ...

    def uncertainty(self, prompt: UncertaintyPrompt) -> bool | None:
        """Return exactly ``True`` to acknowledge unknown outgoing exposure."""
        ...

    def account_change(self, prompt: AccountPrompt) -> bool | None:
        """Return exactly ``True`` to accept the account transition."""
        ...

    def progress_loss(self, prompt: ProgressPrompt) -> bool | None:
        """Return exactly ``True`` to discard the recovery progress."""
        ...
