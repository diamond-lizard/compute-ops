"""Run one hybrid lane in a private, verified directory."""

import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import cast

import pytest
from xfs_hybrid_evidence import Observer
from xfs_hybrid_pins import Pins
from xfs_hybrid_place import where

ROOT = Path(__file__).resolve().parents[2]
_PRIVATE = {
    "home": "HOME",
    "tmp": "TMPDIR",
    "cache": "XDG_CACHE_HOME",
    "hypothesis": "HYPOTHESIS_STORAGE_DIRECTORY",
}
_OPTIONS = ("-o", "addopts=", "-m", "not live", "-p", "no:cacheprovider")


def _source() -> None:
    """Put this checkout's package first and require its concrete origin."""
    sys.path.insert(0, str(ROOT / "src"))
    spec = importlib.util.find_spec("vast_engine")
    wanted = (ROOT / "src" / "vast_engine" / "__init__.py").resolve()
    if spec is None or spec.origin is None or Path(spec.origin).resolve() != wanted:
        message = f"vast_engine does not come from {wanted}"
        raise ValueError(message)


def _private(parent: Path) -> None:
    """Create the private directories that the launcher put in the environment."""
    for name, variable in _PRIVATE.items():
        if os.environ.get(variable) != str(parent / name):
            message = f"{variable} is not the private lane directory"
            raise ValueError(message)
        (parent / name).mkdir(mode=0o700)


def run(parent: Path, kind: str, expected: tuple[int, int]) -> int:
    """Run the planned selection and write exclusive evidence on completion."""
    if Path.cwd().resolve() != ROOT:
        message = "Run the hybrid worker from the checkout root"
        raise ValueError(message)
    if where(parent, kind) != expected:
        message = "Hybrid worker mount or device differs from the coordinator"
        raise ValueError(message)
    base, result = parent / "pytest", parent / "result.json"
    if any(path.exists() or path.is_symlink() for path in (base, result)):
        message = f"Hybrid worker requires unused private paths: {parent}"
        raise ValueError(message)
    _source()
    _private(parent)
    plan = json.loads((parent / "plan.json").read_text(encoding="utf-8"))
    ids = cast("list[str] | None", plan["expected"])
    observer = Observer(cast("list[str]", plan["selectors"]), ids)
    args = [
        *(["tests"] if ids is None else ids),
        *_OPTIONS,
        *("-c", str(ROOT / "pyproject.toml"), "--rootdir", str(ROOT)),
        *("--basetemp", str(base)),
    ]
    status = pytest.main(args, plugins=[Pins(ROOT), observer])
    if where(base if base.is_dir() else parent, kind) != expected:
        message = "Hybrid worker mount or device changed during the run"
        raise ValueError(message)
    report = {"ids": observer.ids, "phases": observer.phases}
    with result.open("x", encoding="utf-8") as sink:
        json.dump(report, sink, allow_nan=False)
    return int(status)


if __name__ == "__main__":
    directory, group, mount_id, device = sys.argv[1:]
    sys.exit(run(Path(directory), group, (int(mount_id), int(device))))
