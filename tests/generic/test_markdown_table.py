"""Tests for the markdown table renderer itself."""

from compute_ops.core.markdown_table import markdown_table


def test_columns_are_padded_to_the_widest_cell() -> None:
    table = markdown_table(("a", "bb"), [("x", "yyy"), ("zz", "1")])
    assert table.splitlines() == [
        "| a  | bb  |",
        "| -- | --- |",
        "| x  | yyy |",
        "| zz | 1   |",
    ]


def test_a_missing_value_becomes_a_dash() -> None:
    table = markdown_table(("a",), [(None,)])
    assert table == "| a |\n| - |\n| - |"


def test_a_pipe_inside_a_cell_cannot_break_the_framing() -> None:
    table = markdown_table(("k",), [("a|b",)])
    assert "a\\|b" in table


def test_a_table_with_no_rows_still_has_its_header() -> None:
    table = markdown_table(("one", "two"), [])
    assert table == "| one | two |\n| --- | --- |"
