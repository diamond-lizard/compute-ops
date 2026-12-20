#!/usr/bin/env python3
# Check evidence from one installation is never accepted for another.
"""Two restored installations can hold the same carried key, file and slot."""

from typing import TYPE_CHECKING

import pytest
from checked_support import kept_pin
from retrieval_support import config

from compute_ops.core.checked_evidence import current_installation
from compute_ops.core.checked_pin import confirm_unchanged, verified_pin
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.ssh_target import SshTarget

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

TARGET = SshTarget(ResourceId("vast", "9"), "proxy", 100, config().ssh_private_key_path)


def installed(parent: Path, name: str) -> Pinned:
    """Restore-like installation holding the same carried pin as any other."""
    (parent / name).mkdir()
    return kept_pin(parent / name, carried=True)


def test_evidence_of_one_installation_is_refused_by_an_identical_twin(
    tmp_path: Path,
) -> None:
    first = installed(tmp_path, "one")
    second = installed(tmp_path, "two")
    first_id = current_installation(first.bound.root)
    second_id = current_installation(second.bound.root)
    assert first_id != second_id
    evidence = verified_pin(first.lookup, TARGET, first_id)
    twin = verified_pin(second.lookup, TARGET, second_id)
    assert (twin.use, twin.saved, twin.payload) == (
        evidence.use,
        evidence.saved,
        evidence.payload,
    )
    confirm_unchanged(first.lookup, TARGET, evidence)
    with pytest.raises(UnverifiedPinError, match="installation changed"):
        confirm_unchanged(second.lookup, TARGET, evidence)


def test_the_installation_noted_before_provider_io_is_enforced(
    tmp_path: Path,
) -> None:
    first = installed(tmp_path, "one")
    second = installed(tmp_path, "two")
    noted = current_installation(first.bound.root)
    with pytest.raises(UnverifiedPinError, match="installation changed"):
        verified_pin(second.lookup, TARGET, noted)
