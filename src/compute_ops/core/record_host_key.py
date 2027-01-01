#!/usr/bin/env python3
# Record an independently verified host key for a recorded live instance.
"""Verified, shown, asked afresh, then rechecked under the writer before any write."""

from typing import TYPE_CHECKING

from compute_ops.core.host_key_decision import describe, require_same
from compute_ops.core.host_key_record_types import Recorded, RecordOutcome, Shown
from compute_ops.core.recovery_permissions import (
    ask,
    recovery_pending,
    require_answer,
)
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.bound_account import require_bound_account
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_first import record_first
from compute_ops.core.state.pin_first_preview import FirstPlan, preview_first
from compute_ops.core.state.pin_first_write import Wanted
from compute_ops.core.state.pin_preview import Preview, Replacement
from compute_ops.core.state.pin_replacing import replace_key
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.host_key_record_types import HostKeyRecording, RecordRequest

DECLINED = "Host key recording declined; nothing was recorded"


def record_host_key(
    recording: HostKeyRecording, request: RecordRequest
) -> RecordOutcome:
    """Record ``request.expected`` for the instance's current endpoint, or refuse.

    Advance consent, and no way to ask, are refused before the account is verified.
    The provider and the local slot are then read with nothing held, the endpoint's
    key is proven to be the expected one, and the operator is asked afresh. After
    the answer the account, endpoint, observed key and every local fact are proven
    again under the writer. A refusal changes nothing; a failure after the intent
    leaves it pending, never trust, for ``resolve_host_key_recording``.
    """
    access, port, confirmation = (
        recording.access,
        recording.port,
        recording.confirmation,
    )
    root = access.root
    require_answer(confirmation, recovering=recovery_pending(root))
    proof = require_proof(access.verify())
    if request.instance.provider != proof.provider:
        message = "The instance belongs to another provider than the account"
        raise StateError(message)
    require_bound_account(root, proof)
    listed = port.listed(request.instance, proof)
    endpoint = listed.endpoint
    label = f"{endpoint[0]}:{endpoint[1]}"
    wanted = Wanted(request.instance, label, request.expected, request.replaces)
    preview = preview_first(root, proof, wanted, recording.reader)
    shown = Shown(proof, listed, port.record(endpoint, request.expected))
    command = access.tool.command_name
    summary = describe(request, preview, label, listed.label, command)
    action = f"record a host key for {label}"
    try:
        agreed = ask(action, summary, confirmation, recovering=preview.recovering)
    except EOFError:
        agreed = False
    if not agreed:
        raise StateError(DECLINED)
    with writer(root) as owner:
        fresh = require_proof(access.verify())
        require_same(port, request, shown, fresh)
        old = preview.saved
        if old is not None and old.file.target == preview.target:
            facts = Preview(
                preview.target,
                old,
                preview.before or b"",
                preview.seen,
                preview.recovering,
            )
            replacement = Replacement(facts, request.expected, shown.record)
            replace_key(owner, fresh, replacement, recording.reader, access.clock)
            kind = Recorded.REPLACED
        else:
            plan = FirstPlan(preview, request.expected, shown.record)
            record_first(owner, fresh, plan, recording.reader, access.clock)
            kind = Recorded.FIRST if old is None else Recorded.MOVED
    now = preview.seen.installation_id
    restored = old is not None and old.issued.installation_id != now
    return RecordOutcome(
        label,
        request.expected,
        kind,
        old.file.fingerprint if old is not None else None,
        restored,
        preview.recovering,
    )
