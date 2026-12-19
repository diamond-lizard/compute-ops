"""Collect or execute one lane in an independently checked XFS directory."""

import json
import os
import sys
from pathlib import Path
from typing import cast

import pytest
from storage_probe import inspect_storage
from xfs_parallel_evidence import Evidence, summarize
from xfs_parallel_plan import modules_for

_OPTIONS = ("-o", "addopts=", "-m", "not live", "-p", "no:cacheprovider", "-rsxX")


def placement(path: Path) -> tuple[int, int]:
    """Return the actual local XFS mount and device of an owned directory."""
    storage = inspect_storage(path)
    if storage.kind != "xfs" or not storage.persistent:
        message = f"Expected persistent XFS; found {storage.kind} at {path}"
        raise ValueError(message)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        info = Path(f"/proc/self/fdinfo/{fd}").read_text(encoding="ascii")
        mount = next(
            (line for line in info.splitlines() if line.startswith("mnt_id:")), ""
        )
        if not mount:
            message = f"Cannot identify XFS mount at {path}"
            raise ValueError(message)
        return int(mount.split()[1]), os.fstat(fd).st_dev
    finally:
        os.close(fd)


def run(parent: Path, expected_placement: tuple[int, int]) -> int:
    """Use only an unused basetemp, and write exclusive evidence on completion."""
    if placement(parent) != expected_placement:
        message = "XFS worker mount or device differs from the coordinator"
        raise ValueError(message)
    base, result = parent / "pytest", parent / "result.json"
    if any(path.exists() or path.is_symlink() for path in (base, result)):
        message = f"XFS worker requires unused private paths: {parent}"
        raise ValueError(message)
    for name in ("home", "tmp", "cache", "hypothesis"):
        (parent / name).mkdir(mode=0o700)
    os.environ.update(
        HOME=str(parent / "home"),
        TMPDIR=str(parent / "tmp"),
        XDG_CACHE_HOME=str(parent / "cache"),
        HYPOTHESIS_STORAGE_DIRECTORY=str(parent / "hypothesis"),
    )
    plan: object = json.loads((parent / "plan.json").read_text(encoding="utf-8"))
    expected = cast("list[str] | None", plan)
    evidence = Evidence(expected)
    selectors = (
        ["tests", "--collect-only", "-qq"]
        if expected is None
        else modules_for(expected)
    )
    status = pytest.main(
        [*selectors, *_OPTIONS, "--basetemp", str(base)], plugins=[evidence]
    )
    report = {"inventory": evidence.inventory, "phases": evidence.phases}
    with result.open("x", encoding="utf-8") as sink:
        json.dump(report, sink, allow_nan=False)
    if not status and expected is not None:
        summarize(expected, evidence.phases)
    return int(status)


if __name__ == "__main__":
    directory, mount_id, device = sys.argv[1:]
    sys.exit(run(Path(directory), (int(mount_id), int(device))))
