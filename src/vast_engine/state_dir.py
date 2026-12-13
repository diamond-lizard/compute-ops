"""Where speakjump-ops keeps its own record of what it has created.

The record follows the standard convention for an application's persistent
state, and is kept separately for each of the two workflows, so that neither
workflow's bookkeeping can interfere with the other's.

This record is only ever a fast, convenient reference. It is never the final
word on what exists: vast.ai's own account state always is.
"""

from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path

STATE_DIR_NAME = "speakjump-ops"


class Workflow(StrEnum):
    """The two workflows, whose records are never mixed together."""

    DEVELOPMENT = "development"
    PRODUCTION = "production"


def state_home(env: Mapping[str, str]) -> Path:
    """Return the base directory for persistent application state.

    Follows the XDG convention: ``XDG_STATE_HOME`` when set to something
    non-empty, and ``~/.local/state`` otherwise. The environment is passed in
    as an ordinary argument so a test can point it at a temporary directory.
    """
    configured = env.get("XDG_STATE_HOME", "").strip()
    if configured:
        return Path(configured)
    return Path.home() / ".local" / "state"


def workflow_state_dir(env: Mapping[str, str], workflow: Workflow) -> Path:
    """Return the directory holding one workflow's records, and only that one's."""
    return state_home(env) / STATE_DIR_NAME / workflow.value
