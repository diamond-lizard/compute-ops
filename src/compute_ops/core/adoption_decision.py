#!/usr/bin/env python3
# Bind an answer to the evidence and local facts the operator was shown.
"""Changed provider facts, path or recovery void it; unrelated revisions do not."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.adoption_state import Local
    from compute_ops.core.adoption_types import Evidence

CHANGED = "Evidence changed since you answered; run adopt again to be asked afresh"


@dataclass(frozen=True, slots=True)
class Agreed:
    """Everything shown to the operator before they answered."""

    evidence: Evidence
    local: Local


def require_unchanged(agreed: Agreed, evidence: Evidence, local: Local) -> None:
    """Refuse unless the answer still stands for what was freshly read.

    The installation and the pending recovery's stamp must be the same; any
    other revision of the same installation is fine while the live target, its
    label and charges, and the applicable path and gaps are exactly as shown.
    """
    shown = agreed.local
    same_state = (local.stamp.installation_id, local.recovery) == (
        shown.stamp.installation_id,
        shown.recovery,
    )
    if (
        not same_state
        or evidence != agreed.evidence
        or local.candidate != shown.candidate
    ):
        raise StateError(CHANGED)
