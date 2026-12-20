"""Carrying out one rental and keeping both halves of what it did.

What a rental says to the operator and what it sends to vast.ai are captured
together here, because the defect these tests exist for lived precisely in the
gap between them: each half was checked on its own, for a plan built separately
by hand, so nothing ever asked whether the two agreed about one same rental.
"""

import io
import json
from typing import TYPE_CHECKING, Any

from fake_access import EchoTransport, access_in
from fake_client import scripted_client
from fake_rental import (
    CAPACITY,
    CREATED,
    LISTED,
    MADE,
    MADE_VOLUME_ID,
    offer_answer,
    request,
    terms,
)
from fake_transport import ok
from resource_fixtures import adopted

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.rent import rent_named_offer

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer


class Rental:
    """One rental, holding what was shown, what was sent, and what it created."""

    def __init__(self, shown: str, sent: dict[str, Any], made: list[int]) -> None:
        """Record the confirmation text, the creation request, and any volume made."""
        self.shown = shown
        self.sent = sent
        self.made = made

    @property
    def attached(self) -> object | None:
        """Return the volume the instance came up with, or None if it had none."""
        info = self.sent.get("volume_info")
        return info["volume_id"] if isinstance(info, dict) else None


def holds(volume_id: int | None, machine_id: int | None) -> Answer:
    """Return the account's volume listing holding exactly one volume."""
    volume = {"id": volume_id, "machine_id": machine_id}
    return ok(json.dumps({"volumes": [volume]}))


def carry_out(
    plan: VolumePlan,
    parent: Path,
    **means: Any,  # noqa: ANN401
) -> Rental:
    """Rent one offer under a plan, capturing both halves of what happened.

    A plan that reuses a volume is given the volume it names, adopted into the
    root and live on the plan's machine, as the account must hold it.
    """
    access, bound, _ = access_in(parent / plan.intent.name)
    supplied = dict(means)
    makes = supplied.pop("can_make", False)
    if makes:
        supplied["terms"] = terms(volume=True)
    answers: list[Answer] = [ok(offer_answer())]
    if plan.intent is VolumeIntent.REUSE:
        adopted(bound, str(plan.existing_volume_id), ResourceKind.VOLUME)
        answers.append(holds(plan.existing_volume_id, plan.existing_machine_id))
    if makes:
        answers += [ok(CAPACITY), ok(offer_answer()), ok(CAPACITY)]
        answers += [ok(MADE), ok(LISTED)]
    transport = EchoTransport([*answers, ok(offer_answer()), ok(CREATED)])
    shown = io.StringIO()
    rent_named_offer(
        scripted_client(transport),
        access,
        request(volume_plan=plan, **supplied),
        Confirmation(given_in_advance=True, output=shown),
    )
    sent: dict[str, Any] = json.loads(transport.requests[-1].body or b"{}")
    made = [
        MADE_VOLUME_ID
        for item in transport.requests
        if item.method == "PUT" and item.url.endswith("/api/v0/volumes/")
    ]
    return Rental(shown.getvalue(), sent, made)
