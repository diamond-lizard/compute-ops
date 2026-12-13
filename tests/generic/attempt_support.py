#!/usr/bin/env python3
# Supply exact, provider-free evidence for disposable rental tests.
"""Small examples of the two accepted quote shapes and a linked rental."""

from dataclasses import replace
from decimal import Decimal
from typing import Final

from vast_engine.state.rental import Attachment, MountLevel, Rental
from vast_engine.state.terms import (
    Applicability,
    Bandwidth,
    InstanceTerms,
    Quote,
    VolumeTerms,
)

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
    VolumeTerms(8, Decimal("0.09"), Decimal("0.001")),
)
