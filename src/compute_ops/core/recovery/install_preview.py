#!/usr/bin/env python3
# Assemble the disclosure a restoration decision binds to; reads only names.
"""Preserved siblings come from the preview's own read of the root."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_disclosure import InstallPreview
from compute_ops.core.recovery.preflight_preview import Scope, preview

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.install_admit import Admitted
    from compute_ops.core.recovery.install_view import Seen
    from compute_ops.core.recovery.preflight_comparison import Comparison


def build_preview(
    root: Path, admitted: Admitted, seen: Seen, found: Comparison
) -> InstallPreview:
    """Show scope, findings, separate questions and the progress at stake."""
    scope = Scope(
        source=admitted.resolved,
        destination=root / "active",
        preserved=seen.preserved,
        snapshot_id=admitted.admission.identity,
    )
    return InstallPreview(
        base=preview(found, seen.outgoing.exposure, scope),
        source_identity=admitted.identity,
        uncertainty=found.outgoing_gaps,
        transitions=found.transitions,
        progress=found.pending,
        interventions=seen.interventions,
    )
