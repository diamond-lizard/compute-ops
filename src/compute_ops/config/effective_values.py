#!/usr/bin/env python3
# Resolve explicitly scoped values without validating inputs a command ignores.
"""Read an override first, then validate only the selected settings value."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.config_errors import ConfigError

if TYPE_CHECKING:
    from collections.abc import Callable


_MISSING: Final = object()
_MARKER: Final = "CHANGE_ME"


class EffectiveSettingError(ConfigError):
    """An invalid effective setting, with no raw input in the diagnostic."""

    def __init__(self, path: str, reason: str, option: str | None = None) -> None:
        """Identify the affected setting and supplying option, if one exists."""
        self.path = path
        self.option = option
        hint = f" ({option})" if option is not None else ""
        super().__init__(f"{path}{hint}: {reason}")


@dataclass(frozen=True, slots=True)
class Setting[T]:
    """An effective field's dotted location, validator, and safe description."""

    path: str
    validate: Callable[[object], T]
    expected: str
    option: str | None = None


def _placeholder(value: object) -> bool:
    return isinstance(value, str) and value.strip() == _MARKER


def _from_file(data: Mapping[str, object], path: str, option: str | None) -> object:
    current: object = data
    prefix: list[str] = []
    for key in path.split("."):
        if _placeholder(current):
            raise EffectiveSettingError(".".join(prefix), "replace CHANGE_ME", option)
        if not isinstance(current, Mapping):
            raise EffectiveSettingError(
                ".".join(prefix), "expected a settings group", option
            )
        current = current.get(key, _MISSING)
        if current is _MISSING:
            return _MISSING
        prefix.append(key)
    return current


def _validated[T](setting: Setting[T], raw: object) -> T:
    if raw is _MISSING:
        raise EffectiveSettingError(setting.path, "is required", setting.option)
    if _placeholder(raw):
        raise EffectiveSettingError(setting.path, "replace CHANGE_ME", setting.option)
    try:
        return setting.validate(raw)
    except ValueError, OverflowError:
        raise EffectiveSettingError(
            setting.path, setting.expected, setting.option
        ) from None


@dataclass(frozen=True, slots=True, repr=False)
class Inputs:
    """One parsed document and the explicitly supplied argument values."""

    file: Mapping[str, object]
    overrides: Mapping[str, object]

    def require[T](self, setting: Setting[T]) -> T:
        """Validate the winning value; do not even read the overridden key."""
        if setting.option is not None and setting.path in self.overrides:
            return _validated(setting, self.overrides[setting.path])
        return _validated(setting, _from_file(self.file, setting.path, setting.option))

    def optional[T](self, setting: Setting[T]) -> T | None:
        """Omit unfilled config-only preferences, not explicitly invalid flags."""
        if setting.option is not None and setting.path in self.overrides:
            return _validated(setting, self.overrides[setting.path])
        raw = _from_file(self.file, setting.path, setting.option)
        if raw is _MISSING or raw is None or _placeholder(raw):
            return None
        return _validated(setting, raw)
