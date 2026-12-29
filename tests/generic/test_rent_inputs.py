#!/usr/bin/env python3
# Verify rental inputs without acting on a provider or state root.
"""All failure-path policy must be present before assessing a paid request."""

import pytest

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.rent_inputs import RentInputs
from compute_ops.config.rent_selection import RentRequest
from compute_ops.config.resolve import resolve_command
from compute_ops.providers.base.identity import ResourceId

_OFFER = ResourceId("vast", "35")
_DATA: dict[str, object] = {
    "state_dir": "/state",
    "ssh_private_key_path": "/key",
    "gpu_count": 1,
    "min_gpu_ram_gb": 12,
    "disk_gb": 27,
    "image": "image-name",
    "cleanup_destroy_attempts": 1,
    "cleanup_destroy_wait_seconds": 7,
    "lock_wait_seconds": 25,
    "readiness_timeout_seconds": 600,
    "status_check_interval_seconds": 6,
    "unclear_outcome_wait_seconds": 60,
    "retry": {
        "initial_backoff_seconds": 1,
        "max_backoff_seconds": 8,
        "max_attempts": 2,
    },
    "providers": {"vast": {"api_key_pass_entry": "reference"}},
}
_SPELLED = "/data dir\t\\x"
_ATTACH = {"new_volume_gb": 8, "mount_path": _SPELLED, "mount_timeout_seconds": 120}


@pytest.mark.parametrize(
    "missing",
    [
        "lock_wait_seconds",
        "cleanup_destroy_attempts",
        "cleanup_destroy_wait_seconds",
        "status_check_interval_seconds",
        "unclear_outcome_wait_seconds",
        "readiness_timeout_seconds",
    ],
)
def test_rent_requires_failure_path_policy_before_spending(missing: str) -> None:
    with pytest.raises(EffectiveSettingError, match=missing):
        resolve_command(
            Inputs({key: value for key, value in _DATA.items() if key != missing}, {}),
            RentRequest(_OFFER),
        )


def test_valid_rental_defaults_never_attach_automatically() -> None:
    found = resolve_command(Inputs({**_DATA, **_ATTACH}, {}), RentRequest(_OFFER))
    assert isinstance(found, RentInputs)
    assert found.attachment is None
    assert found.cleanup.attempts == 1
    assert found.lock_wait_seconds == 25


def test_existing_attachment_ignores_new_capacity_default() -> None:
    volume = ResourceId("vast", "71")
    found = resolve_command(
        Inputs({**_DATA, **_ATTACH, "new_volume_gb": "CHANGE_ME"}, {}),
        RentRequest(_OFFER, volume=volume),
    )
    assert isinstance(found, RentInputs)
    assert found.attachment is not None
    assert found.attachment.volume == volume
    assert found.attachment.size_gb is None
    assert found.attachment.timeout_seconds == 120
    assert found.attachment.mount_path == _SPELLED


@pytest.mark.parametrize(
    "path", ["/a/", "/a//b", "//a", "/a/./b", "/a/../b", "/a\0", "/a\ufffd"]
)
def test_an_unacceptable_mount_path_is_refused_before_spending(path: str) -> None:
    inputs = Inputs({**_DATA, **_ATTACH, "mount_path": path}, {})
    with pytest.raises(EffectiveSettingError, match="mount_path"):
        resolve_command(inputs, RentRequest(_OFFER, volume=ResourceId("vast", "71")))


def test_create_volume_requires_size_and_mount_and_keeps_named_capacity() -> None:
    offer = ResourceId("vast", "88")
    req = RentRequest(_OFFER, create_volume=True, volume_offer=offer)
    with pytest.raises(EffectiveSettingError, match="--new-volume-gb"):
        resolve_command(Inputs(_DATA, {}), req)
    with pytest.raises(EffectiveSettingError, match="--mount-path"):
        resolve_command(Inputs({**_DATA, "new_volume_gb": 8}, {}), req)
    found = resolve_command(Inputs({**_DATA, **_ATTACH}, {"new_volume_gb": 16}), req)
    assert isinstance(found, RentInputs)
    assert found.attachment is not None
    assert (found.attachment.offer, found.attachment.size_gb) == (offer, 16)
