#!/usr/bin/env python3
# Show what a host-key recording means, and bind the answer to what was shown.
"""Target, label, endpoint, key and provenance first; then the provider is rechecked."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.host_key_record_types import (
        HostKeyPort,
        RecordRequest,
        Shown,
    )
    from compute_ops.core.state.pin_first_preview import FirstPreview
    from compute_ops.providers.base.verified_account import VerifiedAccount

CHANGED = "The {} changed since you answered; nothing was recorded"


def describe(
    request: RecordRequest,
    preview: FirstPreview,
    label: str,
    listed: str | None,
    command: str,
) -> str:
    """Return the whole summary shown before the key is recorded.

    ``listed`` is the label the provider lists now; the summary warns if it is not
    the recorded one, which stays as it is.
    """
    found, instance = preview.resource, request.instance
    name = f"{instance.provider}:{instance.native_id}"
    saved = line_safe(found.target.label)
    lines = [
        f"Record the host key of instance {name} (label {saved}) at {label}.",
        (
            f"  expected key: {request.expected} (supplied independently; the "
            "endpoint presents exactly this key)"
        ),
        f"  the instance was recorded by: {found.provenance.value}",
    ]
    if listed != found.target.label:
        now = "no label" if listed is None else f"label {line_safe(listed)}"
        lines.insert(
            1,
            f"Warning: {name} was recorded with label {saved}, but is now listed "
            f"with {now}.",
        )
    if preview.saved is not None:
        old = preview.saved
        restored = old.issued.installation_id != preview.seen.installation_id
        origin = "a restored installation" if restored else "this installation"
        same = old.file.target.endpoint == label
        verb = "replaces" if same else "moves"
        lines.append(
            f"  it {verb} the key {old.file.fingerprint} recorded for "
            f"{old.file.target.endpoint} by {origin}"
        )
    lines.append(
        "  No login, account key or readiness change; only this pin is recorded."
    )
    if preview.recovering:
        lines.append(
            "  Recovery stays active: this is audited as a pin repair; afterwards "
            f"run `{command} restore-state --resume` to reassess."
        )
    return "\n".join(lines)


def require_same(
    port: HostKeyPort, request: RecordRequest, shown: Shown, fresh: VerifiedAccount
) -> None:
    """After the answer: same account, endpoint, label and observed key, or refuse."""
    first = shown.proof
    if (fresh.provider, fresh.account_id) != (first.provider, first.account_id):
        raise StateError(CHANGED.format("provider account"))
    now = port.listed(request.instance, fresh)
    if now.endpoint != shown.listed.endpoint:
        raise StateError(CHANGED.format("provider endpoint"))
    if now.label != shown.listed.label:
        raise StateError(CHANGED.format("provider label"))
    if port.record(now.endpoint, request.expected) != shown.record:
        raise StateError(CHANGED.format("observed key"))
