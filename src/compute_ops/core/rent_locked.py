#!/usr/bin/env python3
# Recheck the accepted plan and deliver it under one writer.
"""A delivery already made is kept even when the writer cannot be released."""

from typing import TYPE_CHECKING

from compute_ops.core.rent_admission import admit
from compute_ops.core.rent_blacklist import noted
from compute_ops.core.rent_delivery import deliver
from compute_ops.core.rent_delivery_lost import unreleased
from compute_ops.core.rent_types import RentResult
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_preview import Preview
    from compute_ops.core.rent_stop import Arguments
    from compute_ops.core.state.exposure import ExposureScope
    from compute_ops.core.state.locks import WriterLock


def _held(
    owner: WriterLock, args: Arguments, seen: Preview, scope: ExposureScope | None
) -> RentResult | Delivery:
    access, request, ports, _ = args
    pre = ports.preflight
    admitted = admit(owner, access, request, pre, seen, acknowledged=scope)
    if isinstance(admitted, RentResult):
        return admitted
    plan, review = admitted.locked, admitted.review
    done = deliver(owner, access, plan, pre.selection, ports.delivery, review)
    return noted(owner, access, plan.offer, done)


def locked(
    args: Arguments, seen: Preview, scope: ExposureScope | None
) -> RentResult | Delivery:
    """Admit and deliver under the writer; return the refusal or the delivery."""
    access = args[0]
    done: RentResult | Delivery | None = None
    try:
        with writer(access.root) as owner:
            done = _held(owner, args, seen, scope)
    except Exception as error:
        if done is None or isinstance(done, RentResult):
            raise
        return unreleased(done, error, access.tool.command_name)
    return done
