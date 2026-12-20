"""Extracting individual settings out of parsed configuration data.

Each helper takes the whole parsed file and the dotted path of one setting
within it, so that whatever goes wrong is reported against the path an operator
would recognise --- ``generic.retry.max_attempts`` rather than ``max_attempts``
with no clue which group it belonged to.
"""

from collections.abc import Mapping

from compute_ops.core.config_errors import (
    MissingSettingError,
    PlaceholderSettingError,
    WrongTypeError,
)

PLACEHOLDER_MARKER = "CHANGE_ME"


def fetch(data: Mapping[str, object], path: str) -> object:
    """Return the raw value at a dotted path, or raise naming the whole path."""
    current: object = data
    for part in path.split("."):
        current = _step(current, part, path)
    return current


def section(data: Mapping[str, object], path: str) -> Mapping[str, object]:
    """Return a nested group of settings, such as a whole named section."""
    value = fetch(data, path)
    if not isinstance(value, Mapping):
        raise WrongTypeError(path, "a group of settings", value)
    return value


def text(data: Mapping[str, object], path: str) -> str:
    """Return a string setting, rejecting one left at its placeholder.

    The placeholder check lives here rather than at the call site so that no
    setting can be read without it.
    """
    value = fetch(data, path)
    if not isinstance(value, str):
        raise WrongTypeError(path, "text", value)
    if PLACEHOLDER_MARKER in value:
        raise PlaceholderSettingError(path, PLACEHOLDER_MARKER)
    return value


def whole_number(data: Mapping[str, object], path: str) -> int:
    """Return an integer setting.

    A boolean is rejected rather than silently accepted as 0 or 1, which Python
    would otherwise allow.
    """
    value = fetch(data, path)
    if isinstance(value, bool) or not isinstance(value, int):
        raise WrongTypeError(path, "a whole number", value)
    return value


def decimal(data: Mapping[str, object], path: str) -> float:
    """Return a number that may carry a fraction.

    A boolean is rejected rather than silently accepted as 0 or 1, and a
    string of digits is not quietly parsed into one: what the file says is
    what the setting is.
    """
    value = fetch(data, path)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise WrongTypeError(path, "a number", value)
    return float(value)


def _step(current: object, part: str, path: str) -> object:
    """Descend one level into parsed data, or raise naming the whole path."""
    if not isinstance(current, Mapping) or part not in current:
        raise MissingSettingError(path)
    return current[part]
