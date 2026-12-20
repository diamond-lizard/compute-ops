#!/usr/bin/env python3
# Read operator YAML without losing duplicate keys or disclosing raw values.
"""Translate YAML input to a mapping or a redacted, positioned diagnostic."""

from typing import TYPE_CHECKING, override

from yaml import SafeLoader, YAMLError
from yaml.constructor import ConstructorError
from yaml.error import MarkedYAMLError

from compute_ops.core.config_errors import ConfigFileMissingError, ConfigMalformedError
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Hashable, Mapping
    from pathlib import Path

    from yaml.nodes import MappingNode

    from compute_ops.core.tool_identity import ToolIdentity


class _SettingsLoader(SafeLoader):
    """Construct only safe YAML and reject duplicate or non-string settings keys."""

    @override
    def construct_mapping(
        self, node: MappingNode, deep: bool = False
    ) -> dict[Hashable, object]:
        """Check every mapping while its key positions are still available."""
        return _unique_mapping(self, node, deep=deep)


def _unique_mapping(
    loader: SafeLoader, node: MappingNode, *, deep: bool
) -> dict[Hashable, object]:
    """Construct values only when the corresponding key is valid and unique."""
    result: dict[Hashable, object] = {}
    for key_node, value_node in node.value:
        key: object = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise ConstructorError(
                None, None, "expected a text key", key_node.start_mark
            )
        if key in result:
            raise ConstructorError(None, None, "duplicate key", key_node.start_mark)
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


def _position(error: YAMLError) -> str:
    """Format the position only; YAML diagnostic text can contain credentials."""
    if isinstance(error, MarkedYAMLError) and (mark := error.problem_mark) is not None:
        return f"invalid YAML at line {mark.line + 1}, column {mark.column + 1}"
    return "invalid YAML"


def parse_config_text(source: str, path: Path) -> Mapping[str, object]:
    """Parse one document; never accept a partially decoded file."""
    loader: _SettingsLoader | None = None
    try:
        loader = _SettingsLoader(source)
        parsed: object = loader.get_single_data()
    except YAMLError as error:
        raise ConfigMalformedError(path, _position(error)) from None
    except ValueError, RecursionError:
        raise ConfigMalformedError(path, "invalid YAML") from None
    finally:
        if loader is not None:
            loader.dispose()
    if not isinstance(parsed, dict):
        raise ConfigMalformedError(path, "it does not describe a group of settings")
    return parsed


def read_config_file(
    path: Path, *, tool: ToolIdentity = DEFAULT_TOOL_IDENTITY
) -> Mapping[str, object]:
    """Read the selected file once without accessing credentials or state."""
    try:
        source = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigFileMissingError(path, f"{tool.command_name} init-config") from None
    except UnicodeError:
        raise ConfigMalformedError(path, "expected UTF-8 text") from None
    return parse_config_text(source, path)
