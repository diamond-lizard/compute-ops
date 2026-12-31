#!/usr/bin/env python3
# Check a volume name is taken whichever of a listed volume's names carries it.
"""Real state; the volume listing is scripted."""

from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from name_support import FREE_NAMES

from compute_ops.core.labels import tool_label
from compute_ops.core.listed_volumes import ListedVolume
from compute_ops.core.name_choice import NameRefusedError, NameSource, choose_name
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

FIXED = UUID("00000000-0000-4000-8000-0000abcdef12")


def test_any_one_of_several_listed_names_takes_the_name(
    installed_bound: Bound,
) -> None:
    label = tool_label("compute_ops", FIXED.hex)
    row = ListedVolume(ResourceId("vast", "5"), frozenset({"other", label}))
    source = NameSource(
        FREE_NAMES.instances, lambda: (row,), FREE_NAMES.sleep, lambda: FIXED
    )
    with pytest.raises(NameRefusedError, match="all in use"):
        choose_name(
            installed_bound.root, source, "vast", ResourceKind.VOLUME, "compute_ops"
        )
