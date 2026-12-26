#!/usr/bin/env python3
# Check that a cleanup settles only if both of its proofs see every instance.
"""The proof which reads and the proof which settles are given separately."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK
from key_sight_support import SEES, UNSHOWN, sighted_as
from rental_recovery_support import resumed
from sighting_support import unseen
from test_unseen_cleanup import MACHINE, Hidden
from test_unseen_resend import interrupted, nap

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_cleanup import cleanup_rental

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("read", "settle"),
    [(SEES, UNSHOWN), (UNSHOWN, SEES)],
    ids=["settling unproven", "reading unproven"],
)
def test_one_unproven_key_leaves_it_pending(
    tmp_path: Path, *, read: bool, settle: bool
) -> None:
    place = interrupted(tmp_path, sighted=False)
    port = Hidden([ABSENT], [ACK, ACK])
    resolved = Resolved(port, sighted_as(place.bound, read))
    with resumed(place.bound) as run:
        held = replace(run, proof=sighted_as(place.bound, settle))
        cleanup_rental(held, place.lookup, resolved, nap)
    assert port.sends == [MACHINE]
    assert unseen(place.access.root) == ["4242"]
