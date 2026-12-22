#!/usr/bin/env python3
# Settle or cancel an interrupted host-key recording from local evidence only.
"""The account is proven by the caller's verifier; no endpoint or key is observed."""

from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_first_preview import pending_recording
from compute_ops.core.state.pin_first_resolution import resolve_recording
from compute_ops.core.state.pin_resolution import (
    pending_replacement,
    resolve_replacement,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.host_key_record_types import HostKeyRecording
    from compute_ops.core.state.pin_evidence import PinFile
    from compute_ops.providers.base.identity import ResourceId


def resolve_host_key_recording(
    recording: HostKeyRecording, instance: ResourceId
) -> PinFile:
    """Record the verified key or keep the old state, never a third.

    Opens no new recording. A first-key, endpoint-moving or same-endpoint
    replacement intent is found in local state; the slot must hold exactly the
    intended key or exactly what it held before, anything else is refused with
    the intent kept. A failure while settling or cancelling also keeps it
    pending, so resolving can be repeated.
    """
    access = recording.access
    proof = require_proof(access.verify())
    root, args = access.root, (recording.reader, access.clock)
    first = pending_recording(root, proof, instance)
    pending = first or pending_replacement(root, proof, instance)
    if pending is None:
        message = "No interrupted host key recording for this instance"
        raise StateError(message)
    resolve = resolve_recording if first else resolve_replacement
    with writer(root) as owner:
        return resolve(owner, proof, pending, *args)
