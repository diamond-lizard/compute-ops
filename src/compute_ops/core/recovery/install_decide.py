#!/usr/bin/env python3
# Decide, before any change, whether the caller consents to this exact restoration.
"""Admission, preview, blockers, pre-consent account reads, then the questions."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_admit import admit
from compute_ops.core.recovery.install_consent import ask
from compute_ops.core.recovery.install_ended import with_ended
from compute_ops.core.recovery.install_kinds import Phase, RefusalKind
from compute_ops.core.recovery.install_preview import build_preview
from compute_ops.core.recovery.install_root import root_kind
from compute_ops.core.recovery.install_stop import refused, refusing
from compute_ops.core.recovery.install_verify import verify_incoming
from compute_ops.core.recovery.install_view import preview_outgoing
from compute_ops.core.recovery.preflight_compare import compare

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_admit import Admitted
    from compute_ops.core.recovery.install_consent import Consents
    from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
    from compute_ops.core.recovery.install_view import Seen
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.state.publication_context import Storage

BLOCKED = "Replacement would discard known unresolved evidence; nothing changed"


@dataclass(frozen=True, slots=True, kw_only=True)
class Decided:
    """Everything the approved restoration is bound to."""

    admitted: Admitted
    seen: Seen
    found: Comparison
    consents: Consents


def decide(request: RestoreInput, storage: Storage, ports: InstallPorts) -> Decided:
    """Stop with a typed result unless every needed consent is exactly true."""
    admitted = admit(request, storage)
    with refusing(RefusalKind.UNSAFE_ROOT, request.root):
        seen = preview_outgoing(request.root, storage, root_kind(request.root))
    found = compare(seen.outgoing.exposure, admitted.incoming)
    admitted = with_ended(request, admitted, found)
    found = compare(seen.outgoing.exposure, admitted.incoming, admitted.ended)
    shown = build_preview(seen.root, admitted, seen, found)
    if found.blocked:
        raise refused(RefusalKind.BLOCKED, BLOCKED, request.root, shown)
    verify_incoming(ports, found.transitions, Phase.BEFORE_CONSENT)
    consents = ask(shown, found, ports)
    return Decided(admitted=admitted, seen=seen, found=found, consents=consents)
