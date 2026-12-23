#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_report_entry.py
"""Help for the report and setup commands loads no library dependency."""

import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src"
CHILD = """
import sys
from compute_ops.main import RootGroup
try:
    RootGroup({"probe": (sys.argv.pop(1), "Probe.")}).main()
except SystemExit:
    print(sorted({"httpx", "pydantic", "sqlite3", "yaml"} & set(sys.modules)))
"""


@pytest.mark.parametrize(
    "target",
    ["report:status", "report:reconcile", "setup_check:setup_check"],
)
def test_help_stays_light(target: str, tmp_path: Path) -> None:
    command = [sys.executable, "-B", "-P", "-c", CHILD, f"compute_ops.cli.{target}"]
    done = subprocess.run(  # noqa: S603
        [*command, "probe", "--help"],
        cwd=tmp_path,
        env={"PYTHONPATH": str(SOURCE)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert "--config-file" in done.stdout
    assert done.stdout.splitlines()[-1] == "[]"
