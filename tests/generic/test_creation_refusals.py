#!/usr/bin/env python3
# Check the refusals of the creation path are registered for callers, with make pytest.
"""Every error the creation path raises on purpose renders as a refusal."""

from vast_engine.refusals import register_refusals
from vast_engine.rent_terms import RentalTermsError
from vast_engine.volume_capacity import StorageRateMissingError
from vast_engine.volume_creation import UnidentifiedVolumeError
from vast_engine.volume_provisioning import CapacityChangedError


def test_the_new_refusals_are_registered_for_callers() -> None:
    errors = (
        RentalTermsError("no accepted terms were supplied"),
        CapacityChangedError("333", "334"),
        StorageRateMissingError(333),
        UnidentifiedVolumeError("speakjump_ops_x"),
    )
    assert all(isinstance(error, register_refusals()) for error in errors)
