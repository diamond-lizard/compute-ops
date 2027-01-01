#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_lost_order.py
"""A report made from memory deletes the volume only after its instance."""

import pytest
from rent_prior_support import AFTER, DISK, MACHINE

from compute_ops.core.rent_delivery_lost import lost
from compute_ops.core.rent_delivery_sent import Dispatched, Made
from compute_ops.providers.base.identity import ResourceId, ResourceKind

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
RUN = "`compute-ops destroy-volume vast:55` once the local problem is solved"
BY_LABEL = (
    ", only after the instance with label lbl is gone and its rental attempt is "
    "released with forget --rental-attempt"
)
ONCE = (
    "Once Vast no longer lists what you destroyed in its console, discard a record "
    "still kept of it with "
)
MACHINE_RECORD = "`compute-ops forget --instance vast:7421`"
DISK_RECORD = "`compute-ops forget --volume vast:55`"
BOTH = f" {ONCE}{MACHINE_RECORD} or {DISK_RECORD}."
ONLY_DISK = f" {ONCE}{DISK_RECORD}."
UNNAMED = (
    " For a creation which stays unresolved, the next rent-instance names the "
    "`forget` command which releases it."
)


def _made(machine: ResourceId | None, *deleted: ResourceKind) -> Dispatched:
    creates = {VOLUME: Made("disk", DISK), INSTANCE: Made("lbl", machine)}
    return Dispatched(creates, set(deleted))


@pytest.mark.parametrize(
    ("sent", "ending", "records"),
    [
        pytest.param(_made(MACHINE), f"{RUN}{AFTER}.", BOTH, id="nothing-sent"),
        pytest.param(
            _made(MACHINE, INSTANCE), f"{RUN}{AFTER}.", BOTH, id="instance-sent"
        ),
        pytest.param(_made(MACHINE, VOLUME), f"{RUN}{AFTER}.", BOTH, id="volume-sent"),
        pytest.param(
            _made(MACHINE, INSTANCE, VOLUME), f"{RUN}{AFTER}.", BOTH, id="both-sent"
        ),
        pytest.param(
            _made(None),
            f"{RUN}{BY_LABEL}.",
            f"{ONLY_DISK}{UNNAMED}",
            id="unidentified-instance",
        ),
        pytest.param(
            Dispatched({VOLUME: Made("disk", DISK)}),
            f"{RUN}.",
            ONLY_DISK,
            id="no-instance",
        ),
    ],
)
def test_the_volume_follows_the_instance(
    sent: Dispatched, ending: str, records: str
) -> None:
    said = lost("why", OSError("disk full"), sent, "compute-ops")
    assert said.endswith(f"{ending}{records}")
