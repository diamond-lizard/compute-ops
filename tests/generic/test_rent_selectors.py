#!/usr/bin/env python3
# Reject incompatible rental and attachment selectors before resolving settings.
"""Configuration cannot authorize a different volume or resource provider."""

import pytest

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.rent_selection import RentRequest
from compute_ops.config.resolve import resolve_command
from compute_ops.providers.base.identity import ResourceId

_OFFER = ResourceId("vast", "35")
_VOLUME = ResourceId("vast", "42")
_FOREIGN = ResourceId("other", "42")


@pytest.mark.parametrize(
    ("request_value", "match"),
    [
        (RentRequest(_OFFER, volume=_VOLUME, create_volume=True), "cannot combine"),
        (RentRequest(_OFFER, volume_offer=_VOLUME), "requires creation"),
        (RentRequest(_OFFER, volume=_FOREIGN), "provider must match"),
        (
            RentRequest(_OFFER, create_volume=True, volume_offer=_FOREIGN),
            "provider must match",
        ),
    ],
)
def test_invalid_attachment_selector_is_rejected_before_settings(
    request_value: RentRequest,
    match: str,
) -> None:
    with pytest.raises(EffectiveSettingError, match=match):
        resolve_command(Inputs({}, {}), request_value)


def test_explicit_size_without_creation_is_not_consent_to_rent_volume() -> None:
    with pytest.raises(EffectiveSettingError, match="requires --create-volume"):
        resolve_command(Inputs({}, {"new_volume_gb": 8}), RentRequest(_OFFER))
