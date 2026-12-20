#!/usr/bin/env python3
# Keep guarded dependencies visible to make imports.
"""Type-only dependencies obey the same boundaries as runtime imports."""

from typing import TYPE_CHECKING

import pytest
from import_fixtures import check_tree

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "guard",
    [
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:",
        "import typing as t\nif t.TYPE_CHECKING:",
    ],
)
def test_guarded_cycle_is_rejected(tmp_path: Path, guard: str) -> None:
    files = {
        "src/pkg/a.py": f"{guard}\n    from . import b as dependency",
        "src/pkg/b.py": "from . import a",
    }
    (issue,) = check_tree(tmp_path, files)
    assert "Circular import" in issue
    assert "pkg.a" in issue
    assert "pkg.b" in issue


def test_guarded_test_dependency_is_rejected(tmp_path: Path) -> None:
    files = {
        "src/app.py": "from typing import TYPE_CHECKING as T\nif T: import pytest as p",
    }
    (issue,) = check_tree(tmp_path, files)
    assert "runtime import of pytest" in issue


@pytest.mark.parametrize("indirect", [False, True])
def test_guarded_credentials_are_rejected(tmp_path: Path, *, indirect: bool) -> None:
    client = "src/compute_ops/providers/vast/vast_client.py"
    helper = "src/compute_ops/providers/vast/helper.py"
    files = {
        "src/compute_ops/providers/vast/credentials.py": "",
        client: "from . import helper",
    }
    files[helper if indirect else client] = (
        "import typing as t\nif t.TYPE_CHECKING:\n"
        "    from .credentials import read_api_key as key"
    )
    (issue,) = check_tree(tmp_path, files)
    assert "compute_ops.providers.vast.vast_client" in issue
    assert "compute_ops.providers.vast.credentials" in issue
    assert ("compute_ops.providers.vast.helper" in issue) is indirect


def test_independent_interface_and_runtime_imports_are_allowed(tmp_path: Path) -> None:
    files = {
        "src/pkg/contracts.py": "class Interface: pass",
        "src/pkg/model.py": "class Model: pass",
        "src/pkg/app.py": (
            "from .model import Model\nfrom typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n    from .contracts import Interface\n"
            "def build(source: Interface) -> Model: return Model()"
        ),
    }
    assert not check_tree(tmp_path, files)
