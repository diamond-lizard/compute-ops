#!/usr/bin/env python3
# Install a verified backup as a gated installation; the step before assessment.
"""No provider mutation, assessment or gate clearing happens here."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_decide import decide
from compute_ops.core.recovery.install_kinds import Phase, RefusalKind
from compute_ops.core.recovery.install_publish import publish
from compute_ops.core.recovery.install_receipt import build_receipt
from compute_ops.core.recovery.install_revalidate import require_same_root, revalidate
from compute_ops.core.recovery.install_root import RootKind
from compute_ops.core.recovery.install_scope import protected_storage
from compute_ops.core.recovery.install_stage import Planned, destination, stage
from compute_ops.core.recovery.install_stop import StoppedError, refusing
from compute_ops.core.recovery.install_verify import verify_incoming
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_decide import Decided
    from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
    from compute_ops.core.recovery.install_results import InstallResult
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.publication_context import Storage


def _under_writer(
    owner: WriterLock,
    storage: Storage,
    request: RestoreInput,
    ports: InstallPorts,
    decided: Decided,
) -> InstallResult:
    seen, found = decided.seen, decided.found
    fresh = revalidate(owner, seen, decided.admitted, request.source)
    proofs = verify_incoming(ports, found.transitions, Phase.AFTER_CONSENT)
    if ports.recheck is not None:
        ports.recheck()
    receipt = build_receipt(
        snapshot_id=decided.admitted.admission.identity,
        now=ports.clock(),
        found=found,
        consents=decided.consents,
        proofs=proofs,
    )
    place = destination(owner, storage, seen, fresh)
    planned = Planned(admitted=decided.admitted, receipt=receipt, destination=place)
    staged = stage(owner, storage, request, ports, planned)
    return publish(owner, storage, staged, receipt)


def _guarded(
    request: RestoreInput,
    storage: Storage,
    ports: InstallPorts,
    decided: Decided,
    done: list[InstallResult],
) -> None:
    where = request.root
    create = decided.seen.kind is not RootKind.LOCKED
    with refusing(RefusalKind.UNSAFE_ROOT, where):
        require_same_root(decided.seen, where)
        with writer(where, create=create, inputs=storage) as owner:
            done.append(_under_writer(owner, storage, request, ports, decided))


def _install(
    request: RestoreInput, storage: Storage, ports: InstallPorts, decided: Decided
) -> InstallResult:
    """Keep a known publication outcome even if releasing the writer fails."""
    done: list[InstallResult] = []
    try:
        _guarded(request, storage, ports, decided, done)
    except StoppedError:
        if not done:
            raise
    return done[0]


def install_snapshot(request: RestoreInput, ports: InstallPorts) -> InstallResult:
    """Install the named backup as a new gated recovery, or say why not.

    Every prompt runs with no writer, guard or database held. Known unresolved
    evidence refuses before any question. Consent binds the displayed scope;
    the writer is retaken and everything is compared before any change. A
    result of ``Installed`` means recovery remains active.
    """
    storage = protected_storage(request)
    try:
        return _install(request, storage, ports, decide(request, storage, ports))
    except StoppedError as stop:
        return stop.result
