#!/usr/bin/env python3
# Share one effective settings resolver across command and library callers.
"""Read configuration once; resolve explicitly selected operations without I/O."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from compute_ops.config.effective_values import Inputs
from compute_ops.config.rent_inputs import RentInputs, resolve_rent
from compute_ops.config.rent_selection import RentRequest
from compute_ops.config.search_inputs import (
    CapacitySearch,
    InstanceSearch,
    resolve_search,
)
from compute_ops.config.setup_inputs import SetupInputs, resolve_setup
from compute_ops.config.state_inputs import StateInputs, resolve_state
from compute_ops.config.yaml_input import read_config_file
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from compute_ops.config.state_selection import StateRequest
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True, slots=True)
class SearchRequest:
    """Explicit selectors for one marketplace operation."""

    provider: str
    capacity: bool = False
    filters: tuple[str, ...] = ()
    volume: ResourceId | None = None


def load_inputs(
    path: Path,
    overrides: Mapping[str, object],
    *,
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY,
) -> Inputs:
    """Parse the selected file once; defer per-command validation."""
    return Inputs(read_config_file(path, tool=tool), overrides)


def resolve_command(
    inputs: Inputs,
    request: StateRequest | RentRequest | SearchRequest | Literal["setup-check"],
    *,
    home: Path | None = None,
) -> StateInputs | RentInputs | CapacitySearch | InstanceSearch | SetupInputs:
    """Resolve one explicit operation; generation never uses input resolution."""
    if request == "setup-check":
        return resolve_setup(inputs, home=home)
    if isinstance(request, SearchRequest):
        return resolve_search(
            inputs,
            provider=request.provider,
            capacity=request.capacity,
            filters=request.filters,
            volume=request.volume,
        )
    if isinstance(request, RentRequest):
        return resolve_rent(inputs, request, home=home)
    return resolve_state(inputs, request, home=home)
