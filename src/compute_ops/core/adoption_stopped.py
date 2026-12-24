#!/usr/bin/env python3
# Imported by adoption writes: word a keep which failed after its first write.
"""The volumes are read again from the state, after that write."""

from typing import TYPE_CHECKING

from compute_ops.core.adoption_state import read_volumes
from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.adoption_state import Local
    from compute_ops.core.state.resources import Target


def stopped(root: Path, target: Target, local: Local, error: Exception) -> str:
    """Say what is already done and how to finish."""
    done = []
    if local.candidate.disposition is Disposition.RETURNED:
        done.append("its earlier record is already gone")
    ended = "automatic cleanup of its rental has ended"
    try:
        volumes = read_volumes(root, target)
    except StateError, OSError:
        done.append(f"{ended}; which volume keeps billing could not be read")
    else:
        names = ", ".join(f"{v.provider}:{v.native_id}" for v in volumes)
        if names:
            done.append(f"{ended} and volume {names} keeps billing")
    cancelled = ", ".join(
        f"{v.provider}:{v.native_id}" for v, _ in local.candidate.cancelled
    )
    if cancelled:
        done.append(f"the unfinished deletion of volume {cancelled} was cancelled")
    if not done:
        done.append(ended)
    blocks = ", the instance still blocks rentals" if local.candidate.past else ""
    facts = "; ".join(done)
    return f"{error}. Adoption is unfinished: {facts}{blocks}; run adopt again"
