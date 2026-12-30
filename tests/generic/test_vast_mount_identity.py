#!/usr/bin/env python3
# Check which mount roots prove, refute or leave open a Vast volume's identity.
"""Lines of the guest's mount table go through the real parser."""

import pytest
from mountinfo_rows import row

from compute_ops.core.guest_mounts import observe_mount
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_mount_identity import IdentityResult
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.vast.volume_identity import mount_identity

MATCH, MISMATCH = IdentityResult.MATCH, IdentityResult.MISMATCH
UNCLEAR = IdentityResult.INCONCLUSIVE


@pytest.mark.parametrize(
    ("root", "expected"),
    [
        ("/volumes/V.19/_data", MATCH),
        ("/var/lib/a\\040b/volumes/V.19/_data", MATCH),
        ("/volumes/V.20/_data", MISMATCH),
        ("/x/volumes/V.119/_data", MISMATCH),
        ("/", UNCLEAR),
        ("/volumes/V.19", UNCLEAR),
        ("/volumes/V.19/_data/sub", UNCLEAR),
        ("/volumes/V.19/_data//deleted", UNCLEAR),
        ("/volumes/V.019/_data", UNCLEAR),
        ("/volumes/V.0/_data", UNCLEAR),
        ("/volumes/19/_data", UNCLEAR),
        ("/volume/V.19/_data", UNCLEAR),
        ("/volumes/V.19/data", UNCLEAR),
        ("/a\ufffd/volumes/V.19/_data", UNCLEAR),
        ("/volumes/V.2\ufffd/_data", UNCLEAR),
        ("volumes/V.19/_data", UNCLEAR),
        ("net:[4026531992]", UNCLEAR),
    ],
)
def test_only_the_volume_directory_of_the_root_decides(
    root: str, expected: IdentityResult
) -> None:
    table = row("/dev/sda4", "/data", root)
    seen = observe_mount(table, "/data")
    assert isinstance(seen, ExactMatch)
    assert mount_identity(ResourceId("vast", "19"), seen.value) is expected
