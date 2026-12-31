#!/usr/bin/env python3
# Keep tool identity independent of the package name and provider.
"""Identity used to label resources and locate or describe operator files."""

from dataclasses import dataclass
from typing import Final

from compute_ops.core.labels import validate_label_prefix


@dataclass(frozen=True, slots=True, kw_only=True)
class ToolIdentity:
    """A tool's stable name, provider label namespace, directories and command."""

    name: str
    label_prefix: str
    config_dir_name: str
    state_dir_name: str
    command_name: str

    def __post_init__(self) -> None:
        """Reject a prefix which no name of this tool, old or new, could carry.

        A prefix too long for new names is accepted, so that its long names are
        still recognised.
        """
        validate_label_prefix(self.label_prefix)


DEFAULT_TOOL_IDENTITY: Final = ToolIdentity(
    name="compute-ops",
    label_prefix="compute_ops",
    config_dir_name="compute-ops",
    state_dir_name="compute-ops",
    command_name="compute-ops",
)
