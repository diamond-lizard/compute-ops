#!/usr/bin/env python3
# Check the union of operation settings without performing a provider request.
"""Collect independent local and provider errors before any setup checks run."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.config import operation_fields as fields
from compute_ops.config.effective_values import EffectiveSettingError
from compute_ops.config.gpu_inputs import GPU_FIELDS
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.provider_reads import configured_providers
from compute_ops.config.read_access import (
    RETRY_ATTEMPTS,
    RETRY_INITIAL,
    RETRY_MAXIMUM,
    ReadAccess,
    credential_entry,
    validated_maximum,
)
from compute_ops.core.config_schema import RetryConfig

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from compute_ops.config.effective_values import Inputs


_REQUIRED = (
    *GPU_FIELDS,
    fields.IMAGE,
    fields.MOUNT_PATH,
    fields.NEW_VOLUME_GB,
    fields.READINESS_WAIT,
    fields.MOUNT_WAIT,
    fields.STATUS_INTERVAL,
    fields.UNCLEAR_WAIT,
    fields.LOCK_WAIT,
    fields.DELETE_ATTEMPTS,
    fields.DELETE_WAIT,
    fields.CHARGES_DAYS,
)


@dataclass(frozen=True, slots=True)
class SetupInputs:
    """Independent settings problems plus the values needed for external checks."""

    providers: tuple[str, ...]
    key_path: Path | None
    state_dir: Path | None
    accesses: Mapping[str, ReadAccess]
    errors: tuple[EffectiveSettingError, ...]


def _collect[T](errors: list[EffectiveSettingError], read: Callable[[], T]) -> T | None:
    try:
        return read()
    except EffectiveSettingError as error:
        errors.append(error)
        return None


def _retry(inputs: Inputs, errors: list[EffectiveSettingError]) -> RetryConfig | None:
    initial = _collect(errors, partial(inputs.require, RETRY_INITIAL))
    maximum = _collect(errors, partial(inputs.require, RETRY_MAXIMUM))
    if initial is not None and maximum is not None:
        maximum = _collect(errors, partial(validated_maximum, initial, maximum))
    attempts = _collect(errors, partial(inputs.require, RETRY_ATTEMPTS))
    if initial is None or maximum is None or attempts is None:
        return None
    return RetryConfig(initial, maximum, attempts)


def resolve_setup(inputs: Inputs, *, home: Path | None = None) -> SetupInputs:
    """Validate settings independently; an unfilled optional model is harmless."""
    errors: list[EffectiveSettingError] = []
    state_dir = _collect(errors, partial(local_state_dir, inputs, home=home))
    key = _collect(errors, partial(fields.operator_key_path, inputs, home=home))
    for setting in _REQUIRED:
        _collect(errors, partial(inputs.require, setting))
    retry = _retry(inputs, errors)
    providers = _collect(errors, partial(configured_providers, inputs))
    if providers == ():
        key_name = "providers"
        errors.append(
            EffectiveSettingError(key_name, "configure at least one provider")
        )
    accesses: dict[str, ReadAccess] = {}
    for provider in providers or ():
        entry = _collect(errors, partial(credential_entry, inputs, provider))
        if retry is not None and entry is not None:
            accesses[provider] = ReadAccess(retry, entry)
    return SetupInputs(providers or (), key, state_dir, accesses, tuple(errors))
