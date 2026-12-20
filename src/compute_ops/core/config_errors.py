"""Errors for locating or parsing the selected operator configuration."""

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
