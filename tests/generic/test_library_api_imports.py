#!/usr/bin/env python3
# Import every supported module in a fresh interpreter and inspect what happened.
"""Importing needs no test helper or Ansible and has no process, network or file use."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src"
HEAVY = ("click", "httpx", "pydantic", "sqlite3", "subprocess", "tqdm", "yaml")
PUBLIC = (
    "compute_ops",
    "compute_ops.ansible",
    "compute_ops.api",
    "compute_ops.api_inputs",
    "compute_ops.api_interaction",
    "compute_ops.api_outcomes",
    "compute_ops.lifecycle",
    "compute_ops.maintenance",
    "compute_ops.reports",
    "compute_ops.types",
)
CHILD = """
import importlib, json, os, sys
sys.path.insert(0, sys.argv[1])
effects = []
def watch(event, args):
    writes = event == "open" and isinstance(args[1], str) and set(args[1]) & set("wax+")
    started = event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec")
    network = event in ("socket.connect", "socket.getaddrinfo", "socket.bind")
    if writes or started or network or event in ("os.mkdir", "os.remove"):
        effects.append(event)
sys.addaudithook(watch)
module = importlib.import_module(sys.argv[2])
missing = [name for name in module.__all__ if not hasattr(module, name)]
loaded = sorted(sys.modules)
print(json.dumps({"missing": missing, "loaded": loaded, "effects": effects}))
"""


def imported(name: str, home: Path) -> dict[str, list[str]]:
    command = [sys.executable, "-I", "-B", "-c", CHILD, str(SOURCE), name]
    done = subprocess.run(  # noqa: S603
        command, cwd=home, env={"HOME": str(home)}, capture_output=True, check=True
    )
    report: dict[str, list[str]] = json.loads(done.stdout)
    return report


@pytest.mark.parametrize("name", PUBLIC)
def test_a_supported_module_imports_without_extras_or_effects(
    name: str, tmp_path: Path
) -> None:
    report = imported(name, tmp_path)
    assert report["missing"] == []
    assert report["effects"] == []
    assert not [m for m in report["loaded"] if m.split(".")[0] == "ansible"]
    assert list(tmp_path.iterdir()) == []


def test_the_package_root_loads_no_heavy_dependency(tmp_path: Path) -> None:
    loaded = imported("compute_ops", tmp_path)["loaded"]
    assert not set(HEAVY) & set(loaded)
