#!/usr/bin/env python3
# Adopt or retain one explicitly named live resource after a fresh, bound answer.
"""Read-only evidence, then an interactive answer, then a locked recheck and write."""

from typing import TYPE_CHECKING

from compute_ops.core.adoption_decision import Agreed, require_unchanged
from compute_ops.core.adoption_observe import observe
from compute_ops.core.adoption_preview import describe
from compute_ops.core.adoption_state import read_local, read_volumes
from compute_ops.core.adoption_types import AdoptionDeclinedError, AdoptionResult
from compute_ops.core.adoption_write import record
from compute_ops.core.recovery_permissions import (
    ask,
    recovery_pending,
    require_answer,
)
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.bound_account import require_bound_account
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.adoption_types import Adoption, AdoptRequest


def adopt(adoption: Adoption, request: AdoptRequest) -> AdoptionResult:
    """Record the named target, or refuse.

    Advance consent is never accepted, and a missing answer is refused before the
    account is verified or anything is read. The provider is only read before the
    prompt, with no lock held, and again under the writer once it is answered, when
    everything must still be as shown. Recovery stays pending until resumed.

    A refusal up to that point changes nothing. Keeping an instance this state
    knew takes several writes; a failure after the first names what is done, and
    adopting again finishes it.
    """
    access, port, confirmation = adoption.access, adoption.port, adoption.confirmation
    root, prefix = access.root, access.tool.label_prefix
    require_answer(confirmation, recovering=recovery_pending(root))
    proof = require_proof(access.verify())
    if not request.identity.provider == port.provider == proof.provider:
        message = f"{request.qualified} is not on the verified account's provider"
        raise StateError(message)
    require_bound_account(root, proof)
    evidence = observe(port, request)
    local = read_local(root, proof, evidence.target, prefix)
    summary = describe(request, evidence, local, access.tool.command_name)
    what = f"{request.kind.value} {request.qualified}"
    recovering = local.recovery is not None
    try:
        agreed = ask(f"adopt {what}", summary, confirmation, recovering=recovering)
    except EOFError:
        agreed = False
    if not agreed:
        raise AdoptionDeclinedError(what)
    with writer(root) as owner:
        fresh = require_proof(access.verify())
        if (fresh.provider, fresh.account_id) != (proof.provider, proof.account_id):
            message = "The provider account changed since you answered; run it again"
            raise StateError(message)
        again = observe(port, request)
        now = read_local(root, fresh, again.target, prefix)
        require_unchanged(Agreed(evidence, local), again, now)
        saved = record(owner, fresh, (again, now), prefix, access.clock())
        found = now.candidate
        volumes = read_volumes(root, again.target) if found.volumes else ()
    return AdoptionResult(
        found.disposition,
        saved,
        again.exposure,
        found.gaps,
        now.recovery is not None,
        volumes,
    )
