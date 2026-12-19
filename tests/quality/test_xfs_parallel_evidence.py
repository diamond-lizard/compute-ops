"""Check real pytest collection and lane results without the full suite."""

import subprocess
import sys
from pathlib import Path

import pytest

_QUALITY = Path(__file__).resolve().parent
_SCRIPT = """
import sys
import pytest
from xfs_parallel_evidence import Evidence, summarize

name, mode = sys.argv[1:]
expected = [f'{name}::test_required'] if mode == 'partial' else None
options = [name, '-q', '-m', 'not live', '-p', 'no:cacheprovider']
if mode == 'complete':
    expected = [f'{name}::test_{case}' for case in ('required', 'skipped', 'xfail')]
if mode == 'collect':
    options.append('--collect-only')
evidence = Evidence(expected)
status = pytest.main(options, plugins=[evidence])
if status or expected is None:
    sys.exit(int(status))
print(summarize(expected, evidence.phases))
"""
_CASES = """
from pathlib import Path
import pytest

def test_required():
    Path('observed').write_text('executed')

@pytest.mark.skip(reason='capability')
def test_skipped():
    pytest.fail('must not execute the skipped case')

@pytest.mark.xfail(reason='known signal')
def test_xfail():
    pytest.fail('expected failure')

@pytest.mark.live
def test_live():
    pytest.fail('must not execute the live case')
"""


def _audit(tmp_path: Path, mode: str) -> subprocess.CompletedProcess[str]:
    path = tmp_path / "test_example.py"
    path.write_text(_CASES, encoding="utf-8")
    command = [sys.executable, "-B", "-c", _SCRIPT, path.name, mode]
    return subprocess.run(  # noqa: S603
        command,
        cwd=tmp_path,
        env={"PYTHONPATH": str(_QUALITY)},
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


@pytest.mark.parametrize(("mode", "status"), [("collect", 0), ("partial", 2)])
def test_no_body_runs_for_collection_or_different_plan(
    tmp_path: Path,
    mode: str,
    status: int,
) -> None:
    result = _audit(tmp_path, mode)
    assert result.returncode == status, result.stdout + result.stderr
    assert not (tmp_path / "observed").exists()


def test_diagnostic_reports_skips_and_xfails_as_not_passed(tmp_path: Path) -> None:
    result = _audit(tmp_path, "complete")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (tmp_path / "observed").read_text(encoding="utf-8") == "executed"
    assert "{'passed': 1, 'skipped': 1, 'xfail': 1}" in result.stdout
