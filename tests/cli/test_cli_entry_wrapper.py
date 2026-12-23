#!/usr/bin/env python3
# Run a disposable copy of the checkout wrapper with a stand-in environment.
"""The wrapper finds its checkout through links and leaves the call unchanged."""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def checkout(base: Path) -> Path:
    script = base / "checkout" / "bin" / "compute-ops"
    script.parent.mkdir(parents=True)
    shutil.copy2(ROOT / "bin" / "compute-ops", script)
    return script


def interpreter(script: Path, mode: int) -> None:
    python = script.parents[1] / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} "$@"\n')
    python.chmod(mode)


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    env = {"PATH": os.defpath, "HOME": str(cwd), "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run(  # noqa: S603
        command, cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


def test_linked_wrapper_keeps_directory_arguments_and_invoked_name(
    tmp_path: Path,
) -> None:
    interpreter(checkout(tmp_path), 0o700)
    link = tmp_path / "on path" / "gpu"
    link.parent.mkdir()
    link.symlink_to(Path("../checkout/bin/compute-ops"))
    work = tmp_path / "work"
    shadow = work / "compute_ops" / "__init__.py"
    shadow.parent.mkdir(parents=True)
    shadow.write_text("raise SystemExit('shadowed by the current directory')\n")

    made = run([str(link), "init-config", "--config-file", "my config.yml"], work)
    assert (made.returncode, made.stderr) == (0, "")
    assert made.stdout == f"Created configuration file: {work / 'my config.yml'}\n"
    assert (work / "my config.yml").is_file()
    assert run([str(link), "--help"], work).stdout.startswith("Usage: gpu ")
    assert run([str(link), "nonsense"], work).returncode == 2


@pytest.mark.parametrize("mode", [None, 0o600])
def test_a_missing_or_unrunnable_interpreter_suggests_uv_sync(
    mode: int | None, tmp_path: Path
) -> None:
    script = checkout(tmp_path)
    if mode is not None:
        interpreter(script, mode)
    done = run([str(script), "--help"], tmp_path)
    assert (done.returncode, done.stdout) == (1, "")
    assert '"uv sync"' in done.stderr
    assert str(script.parents[1]) in done.stderr
