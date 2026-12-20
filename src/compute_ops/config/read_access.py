#!/usr/bin/env python3
# Validate provider access references without opening a credential store.
"""The read policy and selected credential reference are ordinary inputs."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.config.effective_values import EffectiveSettingError, Setting
from compute_ops.config.scalar_types import nonblank_text, positive_integer
from compute_ops.core.config_schema import RetryConfig

if TYPE_CHECKING:
    from compute_ops.config.effective_values import Inputs


_EXPECTED = "expected a positive integer"
_INITIAL = Setting("retry.initial_backoff_seconds", positive_integer, _EXPECTED)
_MAXIMUM = Setting("retry.max_backoff_seconds", positive_integer, _EXPECTED)
_ATTEMPTS = Setting("retry.max_attempts", positive_integer, _EXPECTED)
_VAST_ENTRY = Setting(
    "providers.vast.api_key_pass_entry", nonblank_text, "expected a pass entry"
)


@dataclass(frozen=True, slots=True)
class ReadAccess:
    """Read policy and the reference to credentials, not the credential itself."""

    retry: RetryConfig
    pass_entry: str = field(repr=False)


def require_read_provider(provider: str) -> None:
    """Reject absent and unsupported provider selectors independently of settings."""
    if provider != "vast":
        key = "provider"
        raise EffectiveSettingError(key, "expected a supported provider", "--provider")


def read_access(inputs: Inputs, provider: str) -> ReadAccess:
    """Validate only the explicitly selected provider's section."""
    require_read_provider(provider)
    initial = inputs.require(_INITIAL)
    maximum = inputs.require(_MAXIMUM)
    if maximum < initial:
        raise EffectiveSettingError(
            _MAXIMUM.path, "must not be below retry.initial_backoff_seconds"
        )
    retry = RetryConfig(initial, maximum, inputs.require(_ATTEMPTS))
    return ReadAccess(retry, inputs.require(_VAST_ENTRY))
