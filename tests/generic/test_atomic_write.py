"""Tests that a state file is never left half-written."""

from pathlib import Path

import pytest

from vast_engine import atomic_write
from vast_engine.atomic_write import write_json_atomically, write_text_atomically


def test_content_is_written(tmp_path: Path) -> None:
    target = tmp_path / "records.json"
    write_text_atomically(target, "hello")
    assert target.read_text(encoding="utf-8") == "hello"


def test_missing_parent_directories_are_created(tmp_path: Path) -> None:
    target = tmp_path / "deeper" / "still" / "records.json"
    write_text_atomically(target, "hello")
    assert target.exists()


def test_writing_again_replaces_the_previous_content(tmp_path: Path) -> None:
    target = tmp_path / "records.json"
    write_text_atomically(target, "first")
    write_text_atomically(target, "second")
    assert target.read_text(encoding="utf-8") == "second"


def test_json_is_written_sorted_so_that_diffs_are_meaningful(tmp_path: Path) -> None:
    target = tmp_path / "records.json"
    write_json_atomically(target, {"b": 2, "a": 1})
    content = target.read_text(encoding="utf-8")
    assert content.index('"a"') < content.index('"b"')


def test_an_interrupted_write_leaves_the_previous_content_intact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "records.json"
    write_text_atomically(target, "original")
    monkeypatch.setattr(atomic_write, "_write_and_sync", _explode)
    with pytest.raises(RuntimeError, match="interrupted"):
        write_text_atomically(target, "replacement")
    assert target.read_text(encoding="utf-8") == "original"


def test_an_interrupted_write_leaves_no_temporary_file_behind(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "records.json"
    write_text_atomically(target, "original")
    monkeypatch.setattr(atomic_write, "_write_and_sync", _explode)
    with pytest.raises(RuntimeError, match="interrupted"):
        write_text_atomically(target, "replacement")
    assert list(tmp_path.iterdir()) == [target]


def _explode(handle: int, content: str) -> None:
    """Stand in for a write that dies partway through."""
    message = f"interrupted after {len(content)} characters on handle {handle}"
    raise RuntimeError(message)
