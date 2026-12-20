#!/usr/bin/env python3
# Check an installation bound to a non-Vast owner is refused with make pytest.
"""A tree the publisher would never build still cannot be inspected as managed."""

from typing import TYPE_CHECKING

import pytest
from simulated_installation import simulated_install
from state_support import SECOND

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_v1_requires_the_vast_owner(tmp_path: Path) -> None:
    simulated_install(tmp_path, SECOND)
    with pytest.raises(StateError, match="Vast binding"):
        inspect_installation(tmp_path)
