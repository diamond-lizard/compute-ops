#!/usr/bin/env python3
# Declare the protected inputs of one restoration exactly once; imported, never run.
"""The backup, the scratch and the caller's own inputs are all protected."""

from typing import TYPE_CHECKING

from compute_ops.core.state.publication_context import Storage

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_ports import RestoreInput


def protected_storage(request: RestoreInput) -> Storage:
    """Return the storage whose protected inputs include this request's paths.

    The named backup is kept as given. This is the only place the protected
    tuple is built, and the writer, the checks and the publication all use it.
    """
    base = request.storage
    declared = (request.source, request.scratch, *base.protected)
    return Storage(
        fs=base.fs,
        anchors=base.anchors,
        protected=tuple(dict.fromkeys(declared)),
        input_stat=base.input_stat,
    )
