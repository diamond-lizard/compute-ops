#!/usr/bin/env python3
# Imported through compute_ops.lifecycle: discard what is recorded about a resource.
"""Compose both ways of forgetting; every safety rule stays in the operation."""

from typing import TYPE_CHECKING

from compute_ops.core.forget_forced import forget_forced
from compute_ops.core.forget_run import forget as forget_vanished
from compute_ops.providers.vast.forget_listing import VastForgetPort

if TYPE_CHECKING:
    from compute_ops.api_types import VastSession
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.deletion_port import Target


def forget(
    session: VastSession,
    target: Target,
    confirmation: Confirmation,
    *,
    force: bool = False,
) -> list[str]:
    """Discard the record of a resource not listed, and return what went.

    With ``force`` an instance's records are discarded although they disagree, or
    it is listed or cannot be looked for. Only an interactive answer counts. An
    instance which still runs keeps billing and may go unnoticed. Volumes are
    refused.
    """
    port = VastForgetPort(session.client)
    if force:
        return forget_forced(port, session.state, target, confirmation)
    return forget_vanished(port, session.state, target, confirmation)
