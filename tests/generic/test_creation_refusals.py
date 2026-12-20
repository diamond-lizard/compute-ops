#!/usr/bin/env python3
# Check the refusals of the creation path are registered for callers, with make pytest.
"""Every error the creation path raises on purpose renders as a refusal."""

from compute_ops.providers.vast.refusals import register_refusals
from compute_ops.providers.vast.rent_terms import RentalTermsError
from compute_ops.providers.vast.volume_capacity import StorageRateMissingError
from compute_ops.providers.vast.volume_creation import UnidentifiedVolumeError
from compute_ops.providers.vast.volume_provisioning import CapacityChangedError


def test_the_new_refusals_are_registered_for_callers() -> None:
    errors = (
        RentalTermsError("no accepted terms were supplied"),
        CapacityChangedError("333", "334"),
        StorageRateMissingError(333),
        UnidentifiedVolumeError("compute_ops_x"),
    )
    assert all(isinstance(error, register_refusals()) for error in errors)
