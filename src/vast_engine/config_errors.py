"""Errors raised when the operator's own configuration cannot be used.

Every error here names the specific setting at fault, using the dotted path an
operator would recognise from their own file, so that a message points at the
line to edit rather than at the code that happened to read it. Nothing in this
module ever quotes a setting's *value*, since one of those settings names the
`pass` entry holding a credential.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class ConfigError(Exception):
    """Base class for every problem with the operator's configuration."""


class ConfigFileMissingError(ConfigError):
    """Raised when the operator has no configuration file yet."""

    def __init__(self, path: Path, create_command: str) -> None:
        """Record where a file was expected, and how one is created."""
        self.path = path
        self.create_command = create_command
        message = (
            f"no configuration file at {path}; create one by running '{create_command}'"
        )
        super().__init__(message)


class ConfigMalformedError(ConfigError):
    """Raised when the configuration file is not usable YAML."""

    def __init__(self, path: Path, reason: str) -> None:
        """Record which file could not be parsed, and why."""
        self.path = path
        message = f"configuration file {path} could not be parsed: {reason}"
        super().__init__(message)


class MissingSettingError(ConfigError):
    """Raised when a required setting is absent.

    There is deliberately no fallback layer to consult: the shipped example is
    the only place a default is written down, so an absent setting is an error
    rather than something quietly filled in from elsewhere.
    """

    def __init__(self, setting: str) -> None:
        """Record which setting was being looked for."""
        self.setting = setting
        message = f"required setting is missing: {setting}"
        super().__init__(message)


class WrongTypeError(ConfigError):
    """Raised when a setting holds a value of the wrong kind."""

    def __init__(self, setting: str, expected: str, found: object) -> None:
        """Record the setting, what it should hold, and what it held."""
        self.setting = setting
        message = (
            f"setting {setting} should be {expected}, but holds {type(found).__name__}"
        )
        super().__init__(message)


class InvalidSettingError(ConfigError):
    """Raised when a setting is the right type but an unusable value."""

    def __init__(self, setting: str, requirement: str) -> None:
        """Record the setting and the requirement it failed to meet."""
        self.setting = setting
        message = f"setting {setting} must {requirement}"
        super().__init__(message)


class PlaceholderSettingError(ConfigError):
    """Raised when a setting still holds the shipped example's placeholder.

    An unedited copy of the example must never be mistaken for a configured
    one, so this is an error rather than a warning.
    """

    def __init__(self, setting: str, marker: str) -> None:
        """Record which setting was left unedited, and what marks it so."""
        self.setting = setting
        message = (
            f"setting {setting} still holds the example's '{marker}' "
            f"placeholder; edit your configuration file before running this"
        )
        super().__init__(message)
