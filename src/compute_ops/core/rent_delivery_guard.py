#!/usr/bin/env python3
# Send any failure of a delivery step to cleanup once a create may have left.
"""A failure before that is raised as it is; nothing is claimed about a resource."""

from contextlib import suppress
from typing import TYPE_CHECKING

from compute_ops.core import rent_delivery_reasons as said
from compute_ops.core.rent_delivery_failure import abort
from compute_ops.core.rent_delivery_stopped import worded
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_flow import Flow


def _failed(flow: Flow, step: Callable[[], Delivery]) -> Delivery:
    """Run ``step``; on any error after a create clean up."""
    try:
        return step()
    except Exception as error:
        flow.ending = error  # a plain store: an interrupt from here on keeps it
        if flow.cleaning or not flow.sent.creates:
            raise
        return abort(flow, Status.FAILED, said.reason(error))


def _interrupted(flow: Flow, interrupt: KeyboardInterrupt) -> Delivery:
    """Clean up after an interrupt, naming a failure which came before it."""
    why, failure = said.interrupted_reason(interrupt), None
    if flow.ending is not None:
        with suppress(Exception):  # wording never costs the cleanup
            before, failure = worded(flow, flow.ending)
            why = f"{why}; the failure before it: {before}"
    return abort(flow, Status.INTERRUPTED, why, failure=failure, interrupt=interrupt)


def guarded(flow: Flow, step: Callable[[], Delivery]) -> Delivery:
    """Run ``step``; on an interrupt or any error clean up, once.

    The interrupt is caught around the error handling too: a Ctrl-C which arrives
    after a failure but before its cleanup has begun still cleans up.
    """
    try:
        return _failed(flow, step)
    except KeyboardInterrupt as error:
        if flow.cleaning:
            raise
        return _interrupted(flow, error)
