#!/usr/bin/env python3
# Turn expected Vast read failures during readiness into errors cleanup understands.
"""Imported by the rental adapter around every readiness read."""

from typing import TYPE_CHECKING

from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable


def classified[T](read: Callable[[], T]) -> T:
    """Run ``read``, naming a provider failure or a vanished instance."""
    try:
        return read()
    except VastApiError as error:
        message = "the provider could not be read for readiness"
        raise ProviderCallError(error.provider_failure, message) from None
    except InstanceAbsentError:
        message = "the provider no longer lists the instance"
        raise UnverifiedPinError(message) from None
