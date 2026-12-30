#!/usr/bin/env python3
# Check a rental's volume readiness with the Vast adapter's own reads.
"""Both listings must show the link and the mount root must name the volume."""

from typing import TYPE_CHECKING

import pytest
from vast_volume_readiness_support import GuestSsh, linked, ready

from compute_ops.core import readiness_terms as terms
from compute_ops.core.state.rental import MountLevel

if TYPE_CHECKING:
    from pathlib import Path

LINK = [{"id": 11}]
NOT_VERIFIED, REJECTED = terms.AttachmentNotVerifiedError, terms.AttachmentRejectedError


@pytest.mark.parametrize(
    ("info", "users"), [(LINK, []), (None, [4242])], ids=["instance", "volume"]
)
def test_either_listing_links_the_volume_and_its_root_proves_it(
    tmp_path: Path, info: object, users: list[object]
) -> None:
    ssh = GuestSsh()
    facts = ready(tmp_path, ssh, linked(info, users))
    assert (facts.achieved, facts.completed_at is not None) == (MountLevel.EXACT, True)
    assert ssh.mount_reads() == 1


def test_an_instance_not_shown_linked_is_never_read(tmp_path: Path) -> None:
    ssh = GuestSsh()
    with pytest.raises(NOT_VERIFIED):
        ready(tmp_path, ssh, linked())
    assert ssh.mount_reads() == 0


def test_another_volumes_directory_is_a_definitive_mismatch(tmp_path: Path) -> None:
    ssh = GuestSsh()
    ssh.root = "/volumes/V.12/_data"
    with pytest.raises(REJECTED, match="definitively not"):
        ready(tmp_path, ssh, linked(LINK))
    assert ssh.mount_reads() == 1


@pytest.mark.parametrize("required", list(MountLevel))
def test_an_unfamiliar_root_is_never_accepted_at_a_weaker_level(
    tmp_path: Path, required: MountLevel
) -> None:
    ssh = GuestSsh()
    ssh.root = "/"
    with pytest.raises(NOT_VERIFIED):
        ready(tmp_path, ssh, linked(LINK), required)
    assert ssh.mount_reads() > 1
