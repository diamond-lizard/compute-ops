#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_local_maintenance_entry.py
"""Light help, the live composition and the real prompt, each in a child."""

import subprocess
import sys
from pathlib import Path

import pytest
from cli_local_maintenance_support import write_config
from installation_support import install

SOURCE = Path(__file__).resolve().parents[2] / "src"
HELP = """
import sys
from compute_ops.cli import local_maintenance
try:
    getattr(local_maintenance, sys.argv.pop(1)).main()
except SystemExit:
    print(sorted({"httpx", "pydantic", "sqlite3", "yaml"} & set(sys.modules)))
"""
LIVE = """
import sys
from compute_ops.cli import local_maintenance
getattr(local_maintenance, sys.argv.pop(1)).main()
"""
ASK = """
from compute_ops.cli.local_maintenance_consent import ask_on_stderr
print(repr(ask_on_stderr("Q: ")))
"""


def child(
    folder: Path, code: str, *args: str, answer: str = ""
) -> subprocess.CompletedProcess[str]:
    """Run code with a piped, therefore non-terminal, standard input."""
    return subprocess.run(  # noqa: S603
        [sys.executable, "-B", "-P", "-c", code, *args],
        cwd=folder,
        env={"PYTHONPATH": str(SOURCE)},
        input=answer,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("name", ["backup_state", "migrate_state"])
def test_help_stays_light(name: str, tmp_path: Path) -> None:
    done = child(tmp_path, HELP, name, "--help")
    assert "--config-file" in done.stdout
    assert done.stdout.splitlines()[-1] == "[]"


def test_live_commands_need_no_provider_or_terminal(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    (root / "active" / "known-hosts" / "0000000000000001").unlink()
    config = ["--config-file", str(write_config(tmp_path, str(root)))]
    done = child(tmp_path, LIVE, "migrate_state", *config)
    assert (done.returncode, done.stderr) == (0, "")
    assert "already current" in done.stdout
    done = child(tmp_path, LIVE, "backup_state", *config)
    [saved] = (root / "backups").iterdir()
    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout == f"Backup created: {saved}\n"


def test_a_missing_config_points_to_init_config(tmp_path: Path) -> None:
    config = str(tmp_path / "none.yml")
    done = child(tmp_path, LIVE, "backup_state", "--config-file", config)
    assert (done.returncode, done.stdout) == (1, "")
    assert "init-config" in done.stderr


@pytest.mark.parametrize(("typed", "heard"), [("yes\n", "'yes'\n"), ("", "''\n")])
def test_the_prompt_is_on_stderr_and_closed_input_is_no_answer(
    tmp_path: Path, typed: str, heard: str
) -> None:
    done = child(tmp_path, ASK, answer=typed)
    assert (done.returncode, done.stdout, done.stderr) == (0, heard, "Q: ")
