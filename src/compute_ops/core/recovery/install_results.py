#!/usr/bin/env python3
# Define every outcome of a restoration as its own record; imported, never run.
"""Stopped, declined and installed outcomes stay distinct, never inferred."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.install_disclosure import InstallPreview
    from compute_ops.core.recovery.install_kinds import (
        Decision,
        Difference,
        Phase,
        RefusalKind,
    )
    from compute_ops.core.recovery.install_published import (
        Installed,
        InstalledDisposalPending,
        PublicationUncertain,
    )
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.providers.base.provider_failures import FailureCause


@dataclass(frozen=True, slots=True, kw_only=True)
class Refused:
    """A refusal with sanitized text, the named path and any shown blockers."""

    kind: RefusalKind
    reason: str
    path: Path | None
    preview: InstallPreview | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Declined:
    """No consent; both states are intact."""

    decision: Decision


@dataclass(frozen=True, slots=True, kw_only=True)
class Changed:
    """The approved scope or evidence changed; nothing was installed."""

    difference: Difference
    comparison: Comparison | None


@dataclass(frozen=True, slots=True, kw_only=True)
class IncomingUnverified:
    """The incoming account could not be read; no acknowledgement overrides it."""

    provider: str
    cause: FailureCause | None
    phase: Phase


@dataclass(frozen=True, slots=True, kw_only=True)
class IncomingMismatch:
    """The provider reported a different account than the snapshot binds."""

    provider: str
    expected: str
    found: str
    phase: Phase


type InstallResult = (
    Refused
    | Declined
    | Changed
    | IncomingUnverified
    | IncomingMismatch
    | Installed
    | InstalledDisposalPending
    | PublicationUncertain
)
