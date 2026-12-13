"""Tests for the label that distinguishes our resources from anyone else's."""

from vast_engine.labels import (
    MAX_LABEL_LENGTH,
    TOOL_IDENTIFIER,
    build_label,
    is_ours,
    parse_label,
)


def test_a_label_round_trips_back_to_its_attempt() -> None:
    assert parse_label(build_label("7f3c1e9a")) == "7f3c1e9a"


def test_a_label_names_this_tool_so_it_can_be_searched_for() -> None:
    assert build_label("7f3c1e9a").startswith(TOOL_IDENTIFIER)


def test_a_label_belonging_to_something_else_is_not_ours() -> None:
    assert parse_label("some_other_tool_7f3c1e9a") is None
    assert is_ours("some_other_tool_7f3c1e9a") is False


def test_an_unlabelled_resource_is_not_ours() -> None:
    assert parse_label("") is None
    assert is_ours("") is False


def test_our_prefix_alone_is_not_a_usable_label() -> None:
    assert parse_label(f"{TOOL_IDENTIFIER}_") is None


def test_a_name_merely_beginning_with_ours_is_not_ours() -> None:
    assert parse_label(f"{TOOL_IDENTIFIER}-something-else") is None


def test_a_label_holds_only_what_a_volume_name_may_hold() -> None:
    label = build_label("7f3c1e9a")
    assert label.replace("_", "").isalnum()
    assert len(label) <= MAX_LABEL_LENGTH


def test_our_own_label_is_recognised() -> None:
    assert is_ours(build_label("7f3c1e9a")) is True
