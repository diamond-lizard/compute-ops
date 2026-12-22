#!/usr/bin/env python3
# Describe, before asking, exactly what adopting or retaining one target means.
"""Identity, label, path, charges and missing evidence; never a claim of history."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.adoption_lookup import Disposition

if TYPE_CHECKING:
    from compute_ops.core.adoption_state import Local
    from compute_ops.core.adoption_types import AdoptRequest, Evidence, Exposure

_HEADS: Final = {
    Disposition.MANUAL: "Adopt",
    Disposition.RESTORED_ATTEMPT: "Retain, from a restored unresolved attempt,",
    Disposition.RETAINED_INSTANCE: "Retain the recorded, incompletely ready",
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
}


def _charges(exposure: Exposure) -> str:
    """State the charges shown now, or that none were reported."""
    if exposure.hourly is None:
        return "unknown; the provider showed no rate for it"
    unit = exposure.currency or "(currency not reported)"
    return f"{exposure.hourly} {unit} per hour as shown now; accepted prices unknown"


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
        f"  Charges: {_charges(evidence.exposure)}",
        f"  Missing evidence: {', '.join(found.gaps) or 'none'}",
        "  Nothing at the provider is created, changed, relabelled or deleted;",
        "  no readiness, host-key trust or cleanup authority is gained.",
    ]
    if found.attempt_id is not None:
        lines.append(f"  Historical attempt: {found.attempt_id}")
    if local.recovery is not None:
        lines.append(
            "  Recovery stays active; afterwards run "
            f"`{command} restore-state --resume` to reassess."
        )
    return "\n".join(lines)
