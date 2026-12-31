#!/usr/bin/env python3
# Check what counts as a verified attachment, and how a stage's deadline bounds it.
"""Positive evidence is accepted; wrong stops at once; missing evidence waits."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING, Any, cast

import pytest
from fake_ssh import target as ssh_target
from fake_waiting import instant_waiting
from readiness_fakes import EXACT, FOUND, INSTANCE, OTHER, VOLUME, World

from compute_ops.core.attachment_readiness import verify_mount
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.readiness_terms import (
    AttachmentNotVerifiedError,
    AttachmentRejectedError,
    MountTarget,
)
from compute_ops.core.state.rental import MountLevel
from compute_ops.providers.base import provider_inventory as pi
from compute_ops.providers.base import provider_observation as po
from compute_ops.providers.base.provider_mount_identity import IdentityResult

if TYPE_CHECKING:
    from compute_ops.core.checked_evidence import PinEvidence

STRICT, MINIMUM, PATH = MountLevel.EXACT, MountLevel.ATTACHMENT, "/data dir"
STRAY = po.ExactMatch(replace(FOUND.value, path=FOUND.value.path.parent))
FLOOR, UNCLEAR = (
    pi.VerificationLevel.ATTACHMENT_AND_MOUNT,
    IdentityResult.INCONCLUSIVE,
)


def verify(world: World, required: MountLevel = STRICT) -> MountLevel:
    """Verify the promised attachment in a 120 second stage that starts now."""
    stage = Deadline(120, world.clock.read)
    seen = partial(world.observe, ssh_target(), cast("PinEvidence", None), PATH)
    target = MountTarget(VOLUME, INSTANCE, PATH, required, 120)
    return verify_mount(world, seen, target, instant_waiting(world.clock), stage)


@pytest.mark.parametrize(
    ("level", "required", "achieved"),
    [(EXACT, STRICT, STRICT), (FLOOR, MINIMUM, MINIMUM)],
)
def test_positive_evidence_is_accepted_at_the_level_promised_and_supported(
    level: pi.VerificationLevel, required: MountLevel, achieved: MountLevel
) -> None:
    world = World(level=level)
    assert verify(world, required) is achieved
    assert (world.clock.slept, len(world.seen)) == ([], 1)


@pytest.mark.parametrize(
    ("script", "required"),
    [
        ({"ref": OTHER}, STRICT),
        ({"answer": STRAY}, STRICT),
        ({"identity": IdentityResult.MISMATCH}, STRICT),
        ({"level": FLOOR}, STRICT),
        ({"level": pi.VerificationLevel.UNSUPPORTED}, MINIMUM),
        ({"attached": (OTHER,)}, STRICT),
        ({"attached": (INSTANCE, OTHER)}, STRICT),
    ],
)
def test_wrong_evidence_or_a_capability_gap_stops_at_once(
    script: dict[str, Any], required: MountLevel
) -> None:
    world = World(**script)
    with pytest.raises(AttachmentRejectedError):
        verify(world, required)
    assert (world.clock.slept, len(world.timeouts)) == ([], 1)


@pytest.mark.parametrize(
    ("script", "required"),
    [
        ({"attached": ()}, STRICT),
        ({"attached": None}, STRICT),
        ({"answer": po.CompleteNegative()}, STRICT),
        ({"answer": po.Inconclusive.AMBIGUOUS_MATCH}, STRICT),
        ({"identity": UNCLEAR}, STRICT),
        ({"identity": UNCLEAR}, MINIMUM),
    ],
)
def test_missing_or_unclear_evidence_waits_out_exactly_the_stage(
    script: dict[str, Any], required: MountLevel
) -> None:
    world = World(**script)
    start = world.clock.now
    with pytest.raises(AttachmentNotVerifiedError):
        verify(world, required)
    assert world.clock.now - start == 120
    assert world.timeouts == [120.0 - 10 * step for step in range(12)]
