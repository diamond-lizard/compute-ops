"""Refuse unpinned pytest options, cache, root, or item paths before any body."""

import subprocess
import sys
from pathlib import Path

import pytest

_QUALITY = Path(__file__).resolve().parent
_SCRIPT = """
import sys
from pathlib import Path
import pytest
from xfs_hybrid_pins import Pins

root = Path.cwd().resolve()
args = sys.argv[1:]
status = pytest.main([*args, '--confcutdir', '.'], plugins=[Pins(root)])
sys.exit(int(status))
"""
_BODY = "from pathlib import Path\n\ndef test_it():\n    Path('observed').touch()\n"
_OPTIONS = ["-o", "addopts=", "-m", "not live", "-p", "no:cacheprovider"]
_PINNED = [*_OPTIONS, "-c", "pyproject.toml", "--rootdir", "."]


@pytest.mark.parametrize(
    ("args", "status"),
    [
        (["tests", *_PINNED], 0),
        (["tests", *_PINNED, "-m", "not live or live"], 2),
        (["tests", "-o", "addopts=", "-m", "not live", "-c", "pyproject.toml"], 2),
        (["tests", *_PINNED, "-o", "addopts=-q"], 2),
        (["outside", *_PINNED], 2),
    ],
)
def test_unpinned_session_runs_no_case(
    tmp_path: Path, args: list[str], status: int
) -> None:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    for directory in ("tests", "outside"):
        (tmp_path / directory).mkdir()
        (tmp_path / directory / "test_sample.py").write_text(_BODY, encoding="utf-8")
    command = [sys.executable, "-B", "-c", _SCRIPT, *args]
    result = subprocess.run(  # noqa: S603
        command,
        cwd=tmp_path,
        env={"PYTHONPATH": str(_QUALITY)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == status, result.stdout + result.stderr
    assert (tmp_path / "observed").exists() == (status == 0)
