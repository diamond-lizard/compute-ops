"""Carrying out one rental and keeping both halves of what it did.

What a rental says to the operator and what it sends to vast.ai are captured
together here, because the defect these tests exist for lived precisely in the
gap between them: each half was checked on its own, for a plan built separately
by hand, so nothing ever asked whether the two agreed about one same rental.
"""

import io
import json
from pathlib import Path
from typing import Any

from fake_client import scripted_client
from fake_rental import CREATED, offer_answer, request
from fake_transport import ScriptedTransport, ok

from vast_engine.confirmation import Confirmation
from vast_engine.rent import rent_named_offer
from vast_engine.volume_plan import VolumePlan

MADE_VOLUME_ID = 99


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


def carry_out(
    plan: VolumePlan,
    state_dir: Path,
    **means: Any,  # noqa: ANN401
) -> Rental:
    """Rent one offer under a plan, capturing both halves of what happened."""
    made: list[int] = []

    def provision() -> int:
        made.append(MADE_VOLUME_ID)
        return MADE_VOLUME_ID

    supplied = dict(means)
    if supplied.pop("can_make", False):
        supplied["provision_volume"] = provision
    transport = ScriptedTransport([ok(offer_answer()), ok(CREATED)])
    shown = io.StringIO()
    rent_named_offer(
        scripted_client(transport),
        state_dir,
        request(volume_plan=plan, **supplied),
        Confirmation(given_in_advance=True, output=shown),
    )
    sent: dict[str, Any] = json.loads(transport.requests[1].body or b"{}")
    return Rental(shown.getvalue(), sent, made)
