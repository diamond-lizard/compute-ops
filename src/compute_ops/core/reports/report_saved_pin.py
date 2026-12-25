#!/usr/bin/env python3
# Define and render a restored pin's saved address, apart from ordinary reach.
"""The saved address alone is shown; the live assignment is labelled, never adopted."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_text import code, line_safe

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.reports.report_types import Report, ReportRow
    from compute_ops.core.state.pin_evidence import PinSource

NOTE = (
    "Carried from a restored installation: this installation never confirmed "
    "the key. The command accepts only the saved key and never changes it."
)
NO_USER = "no command: the login user is not established"
UNSPELLABLE = "no command: the login user or saved address cannot be spelled safely"


class Assignment(StrEnum):
    """How the provider's current assignment compares with the saved address."""

    MATCHES = "matches"
    CHANGED = "changed"
    UNVERIFIED = "unverified"


@dataclass(frozen=True, slots=True, kw_only=True)
class SavedEndpoint:
    """A restored pin's saved address, key and strict command; nothing was tested.

    ``assignment`` is an observation from the provider listing, not an ssh test,
    and ``live`` names the endpoint reported now when it differs. The login user
    comes only from the listed endpoint, so ``reach`` is None without one.
    """

    host: str
    port: int
    fingerprint: str
    source: PinSource
    assignment: Assignment
    live: str | None
    user: str | None
    known_hosts: Path
    options: tuple[str, ...] | None
    reach: str | None


def saved_object(saved: SavedEndpoint | None) -> dict[str, object] | None:
    """Return the saved endpoint as JSON, or null when the row has none."""
    if saved is None:
        return None
    return {
        "host": saved.host,
        "port": saved.port,
        "fingerprint": saved.fingerprint,
        "source": saved.source.value,
        "assignment": saved.assignment.value,
        "live_endpoint": saved.live,
        "user": saved.user,
        "known_hosts": str(saved.known_hosts),
        "options": None if saved.options is None else list(saved.options),
        "reach": saved.reach,
        "note": NOTE,
    }


def _line(row: ReportRow, saved: SavedEndpoint) -> str:
    now = f", now {line_safe(saved.live)}" if saved.live else ""
    if saved.reach is not None:
        command = f"command {code(saved.reach)}"
    else:
        command = NO_USER if saved.user is None else UNSPELLABLE
    return (
        f"- {qualified(row.ref)}: saved {line_safe(saved.host)}:{saved.port} "
        f"(live assignment {saved.assignment.value}{now}); "
        f"key {line_safe(saved.fingerprint)}; {command}"
    )


def _saved(row: ReportRow) -> SavedEndpoint | None:
    """Read the optional saved endpoint a promoted row carries."""
    found = getattr(row, "saved", None)
    return found if isinstance(found, SavedEndpoint) else None


def saved_section(report: Report) -> str:
    """List restored pins by their saved address, separate from the reach list."""
    lines = [_line(r, s) for r in report.resources if (s := _saved(r)) is not None]
    if not lines:
        return ""
    return "## Saved endpoints\n\n" + NOTE + "\n\n" + "\n".join(lines)
