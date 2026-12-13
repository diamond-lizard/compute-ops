#!/usr/bin/env python3
# Exercise structural limits and static imports with make pytest.
"""Regression cases for project checks on small, isolated sources."""

import hashlib
from pathlib import Path

from import_graph import check_imports
from source_limits import check_structure, excessive_depth, violations


def test_physical_limits_include_blanks_comments_and_unterminated_lines() -> None:
    python = Path("mod.py")
    shell = Path("tool.sh")
    source = b"# comment\n\n" * 49 + b"value = 1"
    assert not list(violations(python, source))
    assert list(violations(python, source + b"\n\n"))
    assert not list(violations(shell, source + b"\n\n"))
    assert list(violations(shell, source + b"\n\n# end"))


def test_depth_counts_suites_not_continuations() -> None:
    prefix = b"class A:\n    def f(self):\n        if self:\n"
    aligned = b"            return (\n                42\n            )\n"
    assert excessive_depth(prefix + aligned) is None
    assert excessive_depth(prefix + b"            if True:\n                pass") == 5


def test_edits_expire_an_exception_even_at_the_same_size(tmp_path: Path) -> None:
    path = tmp_path / "old.py"
    original = b"# old\n" * 100
    exceptions = {path.as_posix(): hashlib.sha256(original).hexdigest()}
    path.write_bytes(original)
    assert not list(check_structure([path], exceptions))
    path.write_bytes(original.replace(b"old", b"new"))
    errors = list(check_structure([path], exceptions))
    assert any("100 physical lines" in msg for msg in errors)
    assert any("stale exception" in msg for msg in check_structure([], exceptions))


def test_relative_and_function_local_imports_can_close_a_cycle(tmp_path: Path) -> None:
    first = Path("src/pkg/first.py")
    second = Path("src/pkg/second.py")
    (tmp_path / first).parent.mkdir(parents=True)
    (tmp_path / first).write_bytes(b"def run():\n    from . import second\n")
    (tmp_path / second).write_bytes(b"import os\n")
    assert not list(check_imports(tmp_path, [first, second]))
    (tmp_path / second).write_bytes(b"from pkg.first import run\n")
    (cycle,) = check_imports(tmp_path, [first, second])
    assert "pkg.first" in cycle
    assert "pkg.second" in cycle


def test_hypothesis_stays_out_of_runtime(tmp_path: Path) -> None:
    path = Path("src/library.py")
    (tmp_path / path).parent.mkdir()
    (tmp_path / path).write_bytes(b"from hypothesis import strategies\n")
    (message,) = check_imports(tmp_path, [path])
    assert "hypothesis" in message
    assert "library.py" in message
