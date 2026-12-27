#!/usr/bin/env python3
# Send any failure of a delivery step to cleanup once a create may have left.
"""A failure before that is raised as it is; nothing is claimed about a resource."""

from typing import TYPE_CHECKING

from compute_ops.core import rent_delivery_reasons as said
from compute_ops.core.rent_delivery_failure import abort
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_flow import Flow


def guarded(flow: Flow, step: Callable[[], Delivery]) -> Delivery:
    """Run ``step``; on an interrupt or any error clean up, once."""
    try:
        return step()
    except KeyboardInterrupt as error:
        if flow.cleaning:
            raise
        return abort(flow, Status.INTERRUPTED, said.interrupted_reason(error))
    except Exception as error:
        if flow.cleaning or not flow.sent.creates:
            raise
        return abort(flow, Status.FAILED, said.reason(error))
