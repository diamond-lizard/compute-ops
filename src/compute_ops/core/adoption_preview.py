#!/usr/bin/env python3
# Describe, before asking, exactly what adopting or retaining one target means.
"""Identity, label, path, charges and missing evidence; never a claim of history."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.adoption_charges import accepted, current, listed_lines
from compute_ops.core.adoption_kept_preview import kept_lines
from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.returned_history import Past

if TYPE_CHECKING:
    from compute_ops.core.adoption_state import Local
    from compute_ops.core.adoption_types import AdoptRequest, Evidence

_HEADS: Final = {
    Disposition.MANUAL: "Adopt",
    Disposition.RESTORED_ATTEMPT: "Retain, from a restored unresolved attempt,",
    Disposition.RETAINED_INSTANCE: "Retain the recorded, incompletely ready",
    Disposition.RETURNED: "Keep the returned",
}
_EFFECTS: Final = {
    Disposition.MANUAL: "This establishes current management, not historical creation.",
    Disposition.RESTORED_ATTEMPT: (
        "The original attempt is confirmed against this ID; that is neither a "
        "release of uncertainty nor proof it provisioned successfully."
    ),
    Disposition.RETAINED_INSTANCE: (
        "Its usability is unverified, and the old failed-rental cleanup will not run."
    ),
    Disposition.RETURNED: (
        "Its record becomes a manual one; earlier attempts and deletions stay."
    ),
}


_PAST: Final = {
    Past.GONE: "was recorded as gone",
    Past.DELETED: "was recorded as deleted",
    Past.FORGOTTEN: "was recorded as forgotten",
    Past.REMOVED: "was recorded here before and its record has since been removed",
    Past.RELEASED: "had its rental attempt released",
}
_UNPROVEN: Final = "is the unproven candidate of a released rental attempt"


def describe(
    request: AdoptRequest, evidence: Evidence, local: Local, command: str
) -> str:
    """Return the whole summary shown before the operator is asked."""
    found, kind = local.candidate, request.kind.value
    lines = [
        (
            f"{_HEADS[found.disposition]} {kind} {request.qualified} "
            f"(label {evidence.target.label}) in local state."
        ),
        f"  Disposition: {found.disposition.value}",
        f"  {_EFFECTS[found.disposition]}",
        f"  Charges: {current(evidence.exposure)}",
        f"  Accepted terms: {accepted(found)}",
        *listed_lines(found, request, evidence.exposure),
        f"  Missing evidence: {', '.join(found.gaps) or 'none'}",
        "  Nothing at the provider is created, changed, relabelled or deleted;",
        "  no readiness, host-key trust or cleanup authority is gained.",
    ]
    if found.past is not None:
        known = _UNPROVEN if found.unproven else _PAST[found.past]
        lines += [
            f"  This instance {known} and is listed again.",
            "  Keeping it lets rentals start again, and it keeps billing.",
            "  No earlier host key is trusted for it: any stored one is discarded,",
            f"  so verify it anew with `{command} record-host-key` before connecting.",
        ]
    lines += kept_lines(found, request.identity.provider, command)
    if found.attempt_id is not None:
        lines.append(f"  Historical attempt: {found.attempt_id}")
    if local.recovery is not None:
        lines.append(
            "  Recovery stays active; afterwards run "
            f"`{command} restore-state --resume` to reassess."
        )
    return "\n".join(lines)
