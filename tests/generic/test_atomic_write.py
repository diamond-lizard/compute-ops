"""Tests that a state file is never left half-written."""

import errno
import os
import re
from pathlib import Path
from typing import IO

import pytest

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


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
def test_partial_write_never_publishes_or_leaks(
    tmp_path: Path,
    error: type[BaseException],
    *,
    existing: bool,
) -> None:
    target = tmp_path / "records.json"
    if existing:
        write_text_atomically(target, "original")
    borrowed: list[tuple[IO[str], int]] = []
    failure = error("interrupted after a partial write")

    def interrupt(stream: IO[str], content: str) -> None:
        borrowed.append((stream, stream.fileno()))
        stream.write(content[:3])
        stream.flush()
        assert os.fstat(stream.fileno()).st_size == 3
        raise failure

    with pytest.raises(error, match="interrupted") as caught:
        write_text_atomically(target, "replacement", write=interrupt)
    assert caught.value is failure
    ((stream, descriptor),) = borrowed
    assert stream.closed
    with pytest.raises(OSError, match=re.escape(os.strerror(errno.EBADF))) as closed:
        os.fstat(descriptor)
    assert closed.value.errno == errno.EBADF
    if existing:
        assert target.read_bytes() == b"original"
        assert list(tmp_path.iterdir()) == [target]
    else:
        assert not list(tmp_path.iterdir())


def test_failed_replacement_preserves_the_directory(tmp_path: Path) -> None:
    target = tmp_path / "records.json"
    target.mkdir()
    with pytest.raises(IsADirectoryError):
        write_text_atomically(target, "replacement")
    assert target.is_dir()
    assert list(tmp_path.iterdir()) == [target]
