#!/usr/bin/env python3
# Check test-helper visibility and precedence with make pytest.
"""Exercise the import checker against isolated production and test layouts."""

from typing import TYPE_CHECKING

import pytest
from import_fixtures import check_tree

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("helper", "statement"),
    [
        ("tests/quality/source_limits.py", "from source_limits import MAX_DEPTH"),
        ("tests/generic/fake_client.py", "import fake_client"),
        ("tests/new/group/support.py", "def f():\n    import support as helper"),
    ],
)
def test_runtime_dependency_names_the_helper(
    tmp_path: Path,
    helper: str,
    statement: str,
) -> None:
    files = {"src/app.py": statement, helper: ""}
    (message,) = check_tree(tmp_path, files)
    assert "src/app.py" in message
    assert helper in message


def test_multiple_helpers_report_both_paths_instead_of_a_cycle(tmp_path: Path) -> None:
    files = {
        "src/app.py": "import support",
        "tests/a/support.py": "import app",
        "tests/b/support.py": "",
    }
    (message,) = check_tree(tmp_path, files)
    assert "ambiguous" in message
    assert "tests/a/support.py" in message
    assert "tests/b/support.py" in message


def test_sibling_precedes_generic_and_generic_precedes_fallback(tmp_path: Path) -> None:
    files = {
        "tests/local/test_api.py": "import support",
        "tests/local/support.py": "",
        "tests/generic/support.py": "import tests.local.test_api",
        "tests/other/support.py": "import tests.local.test_api",
        "src/app.py": "import support",
    }
    (message,) = check_tree(tmp_path, files)
    assert "tests/generic/support.py" in message
    assert "ambiguous" not in message


def test_legitimate_imports_are_not_mistaken_for_test_helpers(tmp_path: Path) -> None:
    files = {
        "src/app.py": "import json, httpx, yaml, settings",
        "src/settings.py": "",
        "tests/tools/json.py": "",
        "tests/tools/httpx.py": "",
        "tests/tools/yaml.py": "",
        "tests/tools/settings.py": "",
    }
    assert not check_tree(tmp_path, files, runtime_roots=("httpx", "yaml"))


def test_package_members_are_not_implicitly_bare_helpers(tmp_path: Path) -> None:
    files = {
        "src/app.py": "import support",
        "tests/tools/__init__.py": "",
        "tests/tools/support.py": "",
    }
    assert not check_tree(tmp_path, files)


def test_same_named_module_does_not_hide_a_bare_helper(tmp_path: Path) -> None:
    files = {
        "src/app.py": "import support",
        "tests/tools.py": "",
        "tests/tools/support.py": "",
    }
    (message,) = check_tree(tmp_path, files)
    assert "tests/tools/support.py" in message
    assert "src/app.py" in message


def test_initializer_wins_in_either_scan_order(tmp_path: Path) -> None:
    files = {
        "src/app.py": "import support",
        "tests/tools.py": "",
        "tests/tools/__init__.py": "",
        "tests/tools/support.py": "",
    }
    assert not check_tree(tmp_path, files)
    assert not check_tree(tmp_path, dict(reversed(files.items())))
