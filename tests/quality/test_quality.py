#!/usr/bin/env python3
# Exercise structural limits and static imports with make pytest.
"""Regression cases for project checks on small, isolated sources."""

import hashlib
from pathlib import Path

from check_project import runtime_roots
from import_fixtures import check_tree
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
    assert not list(check_imports(tmp_path, [first, second], ()))
    (tmp_path / second).write_bytes(b"from pkg.first import run\n")
    (cycle,) = check_imports(tmp_path, [first, second], ())
    assert "pkg.first" in cycle
    assert "pkg.second" in cycle


def test_hypothesis_stays_out_of_runtime(tmp_path: Path) -> None:
    path = Path("src/library.py")
    (tmp_path / path).parent.mkdir()
    (tmp_path / path).write_bytes(b"from hypothesis import strategies\n")
    (message,) = check_imports(tmp_path, [path], ())
    assert "hypothesis" in message
    assert "library.py" in message


def test_bare_import_of_root_test_helper_is_reported(tmp_path: Path) -> None:
    library = Path("src/library.py")
    helper = Path("tests/conftest.py")
    (tmp_path / library).parent.mkdir()
    (tmp_path / helper).parent.mkdir()
    (tmp_path / helper).write_bytes(b"GENERIC = {}\n")
    (tmp_path / library).write_bytes(b"from conftest import GENERIC\n")
    (message,) = check_imports(tmp_path, [library, helper], ())
    assert "tests.conftest" in message
    assert "library.py" in message


def test_source_module_takes_precedence_over_test_helper(tmp_path: Path) -> None:
    library = Path("src/library.py")
    production = Path("src/settings.py")
    helper = Path("tests/settings.py")
    (tmp_path / library).parent.mkdir()
    (tmp_path / helper).parent.mkdir()
    (tmp_path / library).write_bytes(b"from settings import LIMIT\n")
    (tmp_path / production).write_bytes(b"LIMIT = 10\n")
    (tmp_path / helper).write_bytes(b"LIMIT = 1\n")
    assert not list(check_imports(tmp_path, [library, production, helper], ()))


def test_helper_exemptions_come_only_from_the_selected_manifest(tmp_path: Path) -> None:
    files = {"src/app.py": "import yaml", "tests/tools/yaml.py": ""}
    manifest = tmp_path / "dependencies.toml"
    manifest.write_bytes(b'[project]\ndependencies = ["PyYAML>=6"]\n')
    assert not check_tree(tmp_path, files, runtime_roots=runtime_roots(manifest))
    manifest.write_bytes(b"[project]\n")
    (message,) = check_tree(tmp_path, files, runtime_roots=runtime_roots(manifest))
    assert "tests/tools/yaml.py" in message
