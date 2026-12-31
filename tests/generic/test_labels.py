#!/usr/bin/env python3
# Exercise complete-name recognition, the 20-character limit and the prefix limit.
"""A similar prefix or a near miss never claims a resource."""

from dataclasses import replace

import pytest

from compute_ops.core.labels import is_tool_label, tool_label
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

ATTEMPT = "0123456789abcdef0123456789abcdef"
EARLIER = "0123456789abcdef0123456789ABCDEF"


def test_a_new_name_is_at_most_twenty_characters() -> None:
    name = tool_label(DEFAULT_TOOL_IDENTITY.label_prefix, ATTEMPT)
    assert name == "compute_ops_89abcdef"
    assert len(name) == 20
    assert is_tool_label("compute_ops", name)


def test_a_long_name_from_an_earlier_release_is_still_ours() -> None:
    assert is_tool_label("compute_ops", f"compute_ops_{EARLIER}")


@pytest.mark.parametrize(
    "label",
    [
        "",
        "compute_ops_",
        "compute_ops_abc123",
        "compute_ops_89abcde",
        "compute_ops_89abcdef0",
        "compute_ops_89abcdeg",
        "compute_ops_89ABCDEF",
        "compute_ops_89abcdef\n",
        "compute_ops-89abcdef",
        "compute_ops_extra_89abcdef",
        "another_tool_89abcdef",
        f"compute_ops_{EARLIER}0",
        f"compute_ops_{EARLIER[:-1]}g",
        f"compute_ops_extra_{EARLIER}",
    ],
)
def test_a_near_miss_or_foreign_label_is_not_ours(label: str) -> None:
    assert not is_tool_label("compute_ops", label)


def test_a_shorter_prefix_claims_no_longer_ones_names() -> None:
    assert not is_tool_label("compute", "compute_ops_89abcdef")


def test_a_prefix_of_maximum_width_keeps_the_name_within_twenty() -> None:
    tool = replace(DEFAULT_TOOL_IDENTITY, label_prefix="A_0_A_0_A_Z")
    assert len(tool_label(tool.label_prefix, ATTEMPT)) == 20


def test_a_longer_prefix_keeps_its_long_names_and_gets_no_short_ones() -> None:
    tool = replace(DEFAULT_TOOL_IDENTITY, label_prefix="A_0" * 10 + "Z")
    assert is_tool_label(tool.label_prefix, f"{tool.label_prefix}_{EARLIER}")
    assert not is_tool_label(tool.label_prefix, f"{tool.label_prefix}_89abcdef")


@pytest.mark.parametrize("prefix", ["", "a" * 32, "contains-hyphen", "ä"])
def test_a_prefix_must_fit_the_provider_label_contract(prefix: str) -> None:
    with pytest.raises(ValueError, match="Invalid attempt label prefix"):
        replace(DEFAULT_TOOL_IDENTITY, label_prefix=prefix)
