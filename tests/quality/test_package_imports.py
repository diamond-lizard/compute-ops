#!/usr/bin/env python3
# Check package initialization edges and cycle diagnostics with make pytest.
"""Exercise imports across regular and namespace package boundaries."""

from typing import TYPE_CHECKING

import pytest
from import_fixtures import check_tree

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("statement", ["import pkg.child", "from pkg import child"])
def test_child_import_enters_package(tmp_path: Path, statement: str) -> None:
    files = {
        "src/other.py": f"{statement}\nVALUE = 42",
        "src/pkg/__init__.py": "from other import VALUE",
        "src/pkg/child.py": "",
    }
    (cycle,) = check_tree(tmp_path, files)
    assert "other" in cycle
    assert "pkg" in cycle
    assert "pkg.child" not in cycle


def test_cycle_through_the_child_is_still_detected(tmp_path: Path) -> None:
    files = {
        "src/other.py": "from pkg import child",
        "src/pkg/__init__.py": "",
        "src/pkg/child.py": "import other",
    }
    (cycle,) = check_tree(tmp_path, files)
    assert "pkg.child" in cycle
    assert "other" in cycle


def test_relative_import_enters_only_the_new_package(tmp_path: Path) -> None:
    files = {
        "src/pkg/__init__.py": "from . import caller",
        "src/pkg/caller.py": "from .nested import child",
        "src/pkg/nested/__init__.py": "from .. import caller",
        "src/pkg/nested/child.py": "",
    }
    (cycle,) = check_tree(tmp_path, files)
    assert "pkg.caller" in cycle
    assert "pkg.nested" in cycle
    assert "pkg.nested.child" not in cycle


def test_namespace_does_not_hide_an_outer_initializer(tmp_path: Path) -> None:
    files = {
        "src/app.py": "import pkg.namespace.child",
        "src/pkg/__init__.py": "import app",
        "src/pkg/namespace/child.py": "",
    }
    (cycle,) = check_tree(tmp_path, files)
    assert "pkg" in cycle
    assert "namespace" not in cycle


def test_reexports_and_sibling_imports_do_not_reenter_parent(tmp_path: Path) -> None:
    files = {
        "src/pkg/__init__.py": "from . import a, namespace",
        "src/pkg/a.py": "from . import b",
        "src/pkg/b.py": "from .namespace import child",
        "src/pkg/namespace/child.py": "",
    }
    assert not check_tree(tmp_path, files)


def test_explicit_self_import_remains_a_cycle(tmp_path: Path) -> None:
    (cycle,) = check_tree(tmp_path, {"src/pkg/__init__.py": "import pkg"})
    assert "pkg -> pkg" in cycle
