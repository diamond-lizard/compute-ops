#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_offline_live.py
"""Backup and migration run as installed with the network barred."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from installation_support import install

SOURCE = Path(__file__).resolve().parents[2] / "src"
BARRED = """
import sys
def barrier(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise SystemExit("a provider was contacted")
sys.addaudithook(barrier)
from compute_ops.cli import local_maintenance
getattr(local_maintenance, sys.argv.pop(1)).main()
"""


@pytest.mark.parametrize("name", ["backup_state", "migrate_state"])
def test_live_maintenance_sends_no_request(tmp_path: Path, name: str) -> None:
    root = tmp_path / "state"
    install(root)
    (root / "active" / "known-hosts" / "0000000000000001").unlink()
    config = {
        "state_dir": str(root),
        "providers": {"vast": {"api_key_pass_entry": "unread"}},
    }
    path = tmp_path / "config.yml"
    path.write_text(json.dumps(config), encoding="utf-8")
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-B", "-P", "-c", BARRED, name, "--config-file", str(path)],
        cwd=tmp_path,
        env={"PYTHONPATH": str(SOURCE), "PATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
