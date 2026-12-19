"""Exercise strict contract coverage with real pytest collection and reports."""

import subprocess
import sys
from pathlib import Path

import pytest

_QUALITY = Path(__file__).resolve().parent
_EXERCISE = """
import sys
import pytest
from xfs_contract_evidence import ContractEvidence

file, extra = sys.argv[1:]
evidence = ContractEvidence(frozenset({file}))
args = [file, '-q', '-m', 'not live', '-p', 'no:cacheprovider']
if extra:
    args.extend(['-k', extra])
status = pytest.main(args, plugins=[evidence])
for node, gap in sorted(evidence.gaps().items()):
    print(f'{node}: {gap}')
sys.exit(int(status) or bool(evidence.gaps()))
"""
_CASES = """
import pytest


def test_required(tmp_path):
    record = tmp_path / "contract-record"
    record.write_text("state", encoding="utf-8")
    assert record.read_text(encoding="utf-8") == "state"


@pytest.mark.live
def test_live():
    pytest.fail('must not execute live tests')
"""


def _audit(
    tmp_path: Path, source: str, selection: str = ""
) -> subprocess.CompletedProcess[str]:
    path = tmp_path / "test_contract_example.py"
    path.write_text(source, encoding="utf-8")
    command = [sys.executable, "-B", "-c", _EXERCISE, path.name, selection]
    return subprocess.run(  # noqa: S603
        command,
        cwd=tmp_path,
        env={"PYTHONPATH": str(_QUALITY)},
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def test_all_offline_cases_pass_and_live_is_excluded(tmp_path: Path) -> None:
    result = _audit(tmp_path, _CASES)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed, 1 deselected" in result.stdout


@pytest.mark.parametrize("mark", ["skip", "xfail"])
def test_required_skip_or_expected_failure_is_reported(
    tmp_path: Path, mark: str
) -> None:
    source = _CASES.replace(
        "def test_required(tmp_path):",
        f"@pytest.mark.{mark}\ndef test_required(tmp_path):",
    )
    source = source.replace(
        '    assert record.read_text(encoding="utf-8") == "state"',
        "    pytest.fail('not a passing contract')",
        1,
    )
    result = _audit(tmp_path, source)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "test_contract_example.py::test_required:" in result.stdout
    expected = "skipped" if mark == "skip" else "xfail/xpass"
    assert expected in result.stdout


def test_deselection_cannot_hide_a_required_case(tmp_path: Path) -> None:
    source = (
        _CASES
        + """

def test_other():
    pytest.fail('must not execute a partial inventory')
"""
    )
    result = _audit(tmp_path, source, "test_other")
    assert result.returncode == 2, result.stdout + result.stderr
    output = result.stdout + result.stderr
    assert "Contract selection differs from the offline inventory" in output
    assert "must not execute a partial inventory" not in result.stdout
