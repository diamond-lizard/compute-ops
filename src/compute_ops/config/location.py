#!/usr/bin/env python3
# Resolve configuration and generation-only state locations using XDG.
"""Keep the chosen configuration path independent of file contents."""

from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.core.tool_identity import ToolIdentity


def _xdg_home(
    env: Mapping[str, str], variable: str, fallback: str, home: Path | None
) -> Path:
    candidate = Path(env.get(variable, ""))
    if candidate.is_absolute():
        return candidate
    return (home if home is not None else Path.home()) / fallback


def config_path(
    env: Mapping[str, str],
    *,
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY,
    home: Path | None = None,
    selected: Path | None = None,
) -> Path:
    """Use an explicitly selected config path, or the tool's XDG location."""
    if selected is not None:
        return selected
    return (
        _xdg_home(env, "XDG_CONFIG_HOME", ".config", home)
        / tool.config_dir_name
        / "config.yml"
    )


def initial_state_dir(env: Mapping[str, str], home: Path, tool: ToolIdentity) -> Path:
    """Derive a suggested state directory for a new file, never for a read."""
    return _xdg_home(env, "XDG_STATE_HOME", ".local/state", home) / tool.state_dir_name
