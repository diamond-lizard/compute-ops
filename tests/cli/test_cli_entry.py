#!/usr/bin/env python3
# Start the root command in fresh interpreters and inspect what it imported.
"""Help and usage errors stay light; interruption is quiet but keeps notices."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src"
HEAVY = {"httpx", "pydantic", "sqlite3", "subprocess", "tqdm", "yaml"}
INIT = "compute_ops.cli.init_config"
SEARCH = "compute_ops.cli.search"
CHILD = """
import json, sys
from compute_ops.main import main
try:
    main()
except SystemExit as done:
    print(json.dumps({"code": done.code, "loaded": sorted(sys.modules)}))
"""
INTERRUPTED = """
import sys
from compute_ops.cli.init_config import init_config_command
from compute_ops.main import RootGroup
def stop(env, selected):
    print(f"asked {selected}", flush=True)
    error = KeyboardInterrupt()
    for note in NOTES:
        error.add_note(note)
    raise error
probe = init_config_command(stop)
RootGroup({"probe": ("__main__:probe", "Probe.")}).main()
"""


def child(code: str, args: list[str], home: Path) -> subprocess.CompletedProcess[str]:
    env = {
        "HOME": str(home),
        "PYTHONPATH": str(SOURCE),
        "COMPUTE_OPS_PROGRAM_NAME": "compute-ops",
    }
    command = [sys.executable, "-B", "-P", "-c", code, *args]
    return subprocess.run(  # noqa: S603
        command, cwd=home, env=env, capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize(
    ("args", "code", "leaf", "shown"),
    [
        (["--help"], 0, None, "init-config"),
        ([], 2, None, "init-config"),
        (["nonsense"], 2, None, "No such command 'nonsense'"),
        (["--nonsense"], 2, None, "No such option"),
        (["init-config", "--help"], 0, INIT, "--config-file"),
        (["init-config", "--nonsense"], 2, INIT, "No such option"),
        (["search", "--help"], 0, SEARCH, "--provider"),
        (["search", "--nonsense"], 2, SEARCH, "No such option"),
        *[
            ([name, "--help"], 0, f"compute_ops.cli.{module}", "--config-file")
            for name, module in (
                ("restore-state", "restore"),
                ("rent-instance", "rent"),
                ("destroy-instance", "resource_action"),
                ("destroy-volume", "resource_action"),
                ("forget", "resource_action_forget"),
                ("adopt", "resource_action_records"),
                ("record-host-key", "resource_action_records"),
            )
        ],
    ],
)
def test_help_and_usage_errors_load_only_the_named_parser(
    args: list[str], code: int, leaf: str | None, shown: str, tmp_path: Path
) -> None:
    done = child(CHILD, args, tmp_path)
    report = json.loads(done.stdout.splitlines()[-1])
    loaded = set(report["loaded"])
    assert report["code"] == code
    assert shown in (done.stderr if code else done.stdout)
    assert "Traceback" not in done.stderr
    assert not HEAVY & loaded
    assert leaf is None or leaf in loaded
    assert {INIT, SEARCH} & loaded == ({leaf} & {INIT, SEARCH})
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("notes", [[], ["Incomplete stage retained at /x"]])
def test_interruption_exits_one_and_prints_only_attached_notices(
    notes: list[str], tmp_path: Path
) -> None:
    code = f"NOTES = {notes!r}\n{INTERRUPTED}"
    done = child(code, ["probe", "--config-file", "a b.yml"], tmp_path)
    assert done.returncode == 1
    assert done.stdout == "asked a b.yml\n"
    assert done.stderr == "".join(f"{note}\n" for note in notes)
