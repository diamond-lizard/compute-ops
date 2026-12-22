#!/usr/bin/env python3
# Run `init-config` as an operator would, against a disposable home directory.
"""The generated file matches the example and an occupied path is never touched."""

import subprocess
import sys
from pathlib import Path
from stat import S_IMODE

ROOT = Path(__file__).resolve().parents[2]


def init_config(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, "-B", "-P", "-m", "compute_ops", "init-config", *args]
    env = {"HOME": str(home), "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run(  # noqa: S603
        command, cwd=home, env=env, capture_output=True, text=True, check=False
    )


def test_the_default_file_is_private_and_matches_the_example(tmp_path: Path) -> None:
    done = init_config(tmp_path)
    written = tmp_path / ".config" / "compute-ops" / "config.yml"
    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout == f"Created configuration file: {written}\n"
    assert written.read_bytes() == (ROOT / "config.example.yml").read_bytes()
    assert S_IMODE(written.stat().st_mode) == 0o600


def test_an_existing_unreadable_file_is_refused_and_left_alone(tmp_path: Path) -> None:
    selected = tmp_path / "config.yml"
    selected.write_bytes(b"not: [yaml\xff")
    selected.chmod(0o200)
    done = init_config(tmp_path, "--config-file", str(selected))
    selected.chmod(0o600)
    assert (done.returncode, done.stdout) == (1, "")
    assert "already exists" in done.stderr
    assert "Traceback" not in done.stderr
    assert selected.read_bytes() == b"not: [yaml\xff"


def test_an_unusable_destination_reports_the_failure(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("")
    done = init_config(tmp_path, "--config-file", str(blocker / "config.yml"))
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr.startswith("Error: ")
    assert str(blocker) in done.stderr
    assert "Traceback" not in done.stderr
