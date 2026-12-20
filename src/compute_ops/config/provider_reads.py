#!/usr/bin/env python3
# Separate configured and evidenced provider scopes from usable read access.
"""A failure in one report provider cannot erase another provider's settings."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.config.effective_values import EffectiveSettingError, Setting
from compute_ops.config.read_access import read_access

if TYPE_CHECKING:
    from collections.abc import Iterable

    from compute_ops.config.effective_values import Inputs
    from compute_ops.config.read_access import ReadAccess


def _provider_mapping(value: object) -> tuple[str, ...]:
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str) or not key for key in value
    ):
        message = "expected a settings group of providers"
        raise ValueError(message)
    return tuple(value)


_PROVIDERS = Setting(
    "providers", _provider_mapping, "expected a settings group of providers"
)


@dataclass(frozen=True, slots=True)
class ProviderReads:
    """Per-provider access or a redacted failure, never an invented inventory."""

    access: Mapping[str, ReadAccess]
    failures: Mapping[str, EffectiveSettingError]
    discovery_error: EffectiveSettingError | None = None


def configured_providers(inputs: Inputs) -> tuple[str, ...]:
    """Presence configures a provider; a missing group configures none."""
    return inputs.require(_PROVIDERS) if _PROVIDERS.path in inputs.file else ()


def resolve_reads(
    inputs: Inputs,
    providers: Iterable[str],
    *,
    strict: bool = False,
) -> ProviderReads:
    """Check only selected providers, retaining errors for reporting workflows."""
    selected = tuple(dict.fromkeys(providers))
    if strict:
        return ProviderReads(
            {provider: read_access(inputs, provider) for provider in selected}, {}
        )
    available: dict[str, ReadAccess] = {}
    failures: dict[str, EffectiveSettingError] = {}
    for provider in selected:
        try:
            available[provider] = read_access(inputs, provider)
        except EffectiveSettingError as error:
            failures[provider] = error
    return ProviderReads(available, failures)


def report_reads(inputs: Inputs, evidenced: tuple[str, ...] = ()) -> ProviderReads:
    """Keep a malformed group visible while checking evidenced providers."""
    try:
        selected = configured_providers(inputs)
    except EffectiveSettingError as error:
        result = resolve_reads(inputs, evidenced)
        return ProviderReads(result.access, result.failures, error)
    return resolve_reads(inputs, (*selected, *evidenced))
