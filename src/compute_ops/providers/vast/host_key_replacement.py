#!/usr/bin/env python3
# Replace one instance's recorded host key, once shown and explicitly approved.
"""Provider and observer are read before the answer and again under the writer.

The caller names the old and the new fingerprint. Before the answer nothing is
held. After it the writer is taken first, then the account, the endpoint and
the observed key are proven again with no installation guard and no SQL open;
the state layer then compares the exact local record, file and recovery mode
before changing anything. Advance consent is refused: the approval is given
now, for these two fingerprints.
"""

from typing import TYPE_CHECKING

from compute_ops.core.confirmation import confirmed
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_preview import Replacement, preview_replacement
from compute_ops.core.state.pin_replacing import replace_key
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.host_key_evidence import observed_record
from compute_ops.providers.vast.host_key_facts import facts, recheck
from compute_ops.providers.vast.host_key_types import HostKeyOutcome

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.providers.vast.host_key_types import HostKeyAccess, HostKeyRequest


def _summary(
    request: HostKeyRequest, label: str, *, restored: bool, recovering: bool
) -> str:
    origin = "a restored installation" if restored else "this installation"
    text = (
        f"Replace the host key of instance {request.instance.native_id} at {label}.\n"
        f"  old key: {request.old} (recorded by {origin})\n"
        f"  new key: {request.new} (supplied independently, observed at the endpoint)\n"
        "Afterwards only the new key is trusted for this instance."
    )
    if recovering:
        text += (
            "\nA restoration recovery is active: this replacement is recorded in"
            " its audit as a pin repair and does not complete the recovery."
        )
    return text


def replace_host_key(
    access: HostKeyAccess, request: HostKeyRequest, confirmation: Confirmation
) -> HostKeyOutcome:
    """Replace the recorded key ``old`` with the verified ``new`` one, or refuse.

    A refusal before the intent is committed leaves the recorded key, its file
    and the state exactly as they were. A failure after it (staging, swap,
    sync or settlement) leaves a pending replacement and possibly a replacement
    sibling. The library offers neither key until resolution settles or cancels it.
    """
    if confirmation.given_in_advance:
        message = "Replacing a host key needs approval now; omit advance consent"
        raise StateError(message)
    if request.old == request.new:
        message = "The new key must differ from the recorded key"
        raise StateError(message)
    proof, endpoint = facts(access, request)
    label = f"{endpoint[0]}:{endpoint[1]}"
    preview = preview_replacement(
        access.root, proof, request.instance, label, access.reader
    )
    if preview.saved.file.fingerprint != request.old:
        message = "The recorded key is not the expected old key"
        raise StateError(message)
    record = observed_record(
        access.observe, access.reader, access.workspace, endpoint, request.new
    )
    restored = preview.saved.issued.installation_id != preview.seen.installation_id
    action = f"replace the recorded host key of {label}"
    summary = _summary(request, label, restored=restored, recovering=preview.recovering)
    if not confirmed(action, summary, confirmation):
        message = "Host key replacement declined; nothing was replaced"
        raise StateError(message)
    with writer(access.root) as owner:
        proof = recheck(access, request, proof, endpoint, record)
        plan = Replacement(preview, request.new, record)
        replace_key(owner, proof, plan, access.reader, access.clock)
    return HostKeyOutcome(label, request.old, request.new, restored)
