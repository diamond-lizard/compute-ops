#!/usr/bin/env python3
# Exercise complete-label matching and the provider's label width.
"""A similar prefix or malformed attempt ID never claims a resource."""

from dataclasses import replace

import pytest

from compute_ops.core.labels import parse_label
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

ATTEMPT = "0123456789abcdef0123456789ABCDEF"


def test_a_complete_label_returns_the_attempt_verbatim() -> None:
    assert parse_label("compute_ops", f"compute_ops_{ATTEMPT}") == ATTEMPT


@pytest.mark.parametrize(
    "label",
    [
        "",
        "compute_ops_",
        "compute_ops_abc123",
        f"compute_ops_{ATTEMPT}0",
        f"compute_ops_{ATTEMPT[:-1]}g",
        f"compute_ops_{ATTEMPT}\n",
        f"compute_ops-{ATTEMPT}",
        f"compute_ops_extra_{ATTEMPT}",
        f"another_tool_{ATTEMPT}",
    ],
)
def test_an_incomplete_or_foreign_label_is_not_ours(label: str) -> None:
    assert parse_label("compute_ops", label) is None


def test_a_prefix_of_maximum_width_leaves_room_for_the_attempt() -> None:
    tool = replace(DEFAULT_TOOL_IDENTITY, label_prefix="A_0" * 10 + "Z")
    label = f"{tool.label_prefix}_{ATTEMPT}"
    assert len(label) == 64
    assert parse_label(tool.label_prefix, label) == ATTEMPT


@pytest.mark.parametrize("prefix", ["", "a" * 32, "contains-hyphen", "ä"])
def test_a_prefix_must_fit_the_provider_label_contract(prefix: str) -> None:
    with pytest.raises(ValueError, match="Invalid attempt label prefix"):
        replace(DEFAULT_TOOL_IDENTITY, label_prefix=prefix)
