#!/usr/bin/env python3
# Supply exact, provider-free evidence for disposable rental tests.
"""Small examples of the two accepted quote shapes and a linked rental."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING, Final

from name_support import checked

from compute_ops.core.state.creation_request import CreateRequest
from compute_ops.core.state.creation_result import CreationResult
from compute_ops.core.state.pin_slots import PinInventory
from compute_ops.core.state.rental import Attachment, MountLevel, Rental
from compute_ops.core.state.resources import Observation, Provenance, Target
from compute_ops.core.state.terms import (
    Applicability,
    Bandwidth,
    InstanceTerms,
    Quote,
    VolumeTerms,
)
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt

POLICY: Final = Rental(
    prefix="compute_ops",
    create_limit=2,
    cleanup_limit=3,
    cleanup_wait_s=30,
    readiness_timeout_s=600,
)
MOUNT: Final = Attachment("/data dir//", MountLevel.EXACT, 120)
FRESH: Final = replace(POLICY, attachment=MOUNT)
COMPUTE: Final = InstanceTerms(
    64,
    Decimal("0.012345678901234567890123456789"),
    Bandwidth(Applicability.PUBLISHED, Decimal(0), "GB"),
    Bandwidth(Applicability.NOT_APPLICABLE),
)
INSTANCE: Final = Quote("offer:001", "USD", COMPUTE)
VOLUME: Final = Quote(
    "capacity:01",
    "USD",
    VolumeTerms(8, Decimal("0.09"), Decimal("0.001"), 20),
)
EMPTY_PINS: Final = PinInventory(frozenset())


def prepared(quote: Quote) -> CreateRequest:
    """Represent a rechecked offer with a vacant private pin directory."""
    return CreateRequest(quote, EMPTY_PINS, checked())


def identified(attempt: Attempt, native_id: str, at: int) -> CreationResult:
    """Supply a verified result from the original live dispatch loop."""
    identity = ResourceId(attempt.provider, native_id)
    target = Target(identity, attempt.quote.kind, attempt.label)
    observation = Observation(target, at, EMPTY_PINS)
    return CreationResult(attempt.attempt_id, observation, Provenance.RENTAL)
