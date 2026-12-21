#!/usr/bin/env python3
# Name the closed sets of reasons and steps in a restoration; never run.
"""Each set is its own question; none of them implies another."""

from enum import StrEnum


class RefusalKind(StrEnum):
    """Why nothing was installed; the state and the backup are unchanged."""

    UNSAFE_INPUT = "unsafe_input"
    UNSAFE_ROOT = "unsafe_root"
    INCOMPATIBLE_BACKUP = "incompatible_backup"
    BLOCKED = "blocked"
    BUSY = "busy"
    STAGING = "staging"


class Decision(StrEnum):
    """The question answered with anything but exactly true."""

    RESTORE = "restore"
    UNCERTAINTY = "uncertainty"
    ACCOUNT_CHANGE = "account_change"
    PROGRESS_LOSS = "progress_loss"


class Difference(StrEnum):
    """What changed between the shown state and the state under the writer."""

    SOURCE = "source"
    ROOT = "root"
    DESTINATION = "destination"
    OUTGOING = "outgoing"
    INCOMING = "incoming"
    PROGRESS = "progress"
    BLOCKER = "blocker"


class Phase(StrEnum):
    """When an incoming account was read."""

    BEFORE_CONSENT = "before_consent"
    AFTER_CONSENT = "after_consent"


class NextStep(StrEnum):
    """The only condition left; this operation never assesses or resumes."""

    ASSESS_RECOVERY = "assess_recovery"
    INSPECT_DISPOSAL = "inspect_disposal"
