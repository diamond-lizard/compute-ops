"""Exercise additive XFS contracts through actual pytest selection and reports."""

import subprocess
import sys
from pathlib import Path

import pytest

_BASE = "tests/test_base.py"
_PIN = "tests/test_pin.py"
_EXACT = f"{_PIN}::test_reviewed[True]"
_QUALITY = Path(__file__).resolve().parent
_SCRIPT = """
import sys
import pytest
from xfs_contract_evidence import ContractEvidence
from xfs_contract_selection import contract_selectors

base, node, selection = sys.argv[1:]
modules = (base,)
exact = (node,)
selectors = contract_selectors(modules, exact)
args = [*selectors, '-q', '-m', 'not live', '-p', 'no:cacheprovider']
if selection:
    args.extend(['-k', selection])
evidence = ContractEvidence(frozenset(modules), frozenset(exact))
status = pytest.main(args, plugins=[evidence])
sys.exit(int(status) or bool(evidence.gaps()))
"""
_BASE_SOURCE = """
from pathlib import Path

def test_first():
    Path('base-observed').write_text('first', encoding='utf-8')

def test_second():
    Path('second-observed').touch()
"""
_PIN_SOURCE = """
import pytest
from pathlib import Path

@pytest.mark.parametrize('reviewed', [False, True])
def test_reviewed(reviewed):
    assert reviewed, 'unreviewed parameter ran'
    Path('exact-observed').write_text('exact', encoding='utf-8')
"""


def _audit(tmp_path: Path, node: str, selection: str = "", mark: str = "") -> int:
    (tmp_path / "tests").mkdir()
    (tmp_path / _BASE).write_text(_BASE_SOURCE, encoding="utf-8")
    source = _PIN_SOURCE.replace(
        "@pytest.mark.parametrize", mark + "@pytest.mark.parametrize"
    )
    (tmp_path / _PIN).write_text(source, encoding="utf-8")
    command = [sys.executable, "-B", "-c", _SCRIPT, _BASE, node, selection]
    return subprocess.run(  # noqa: S603
        command,
        cwd=tmp_path,
        env={"PYTHONPATH": str(_QUALITY)},
        timeout=15,
        check=False,
    ).returncode


def test_exact_case_runs_beside_every_base_case(tmp_path: Path) -> None:
    assert _audit(tmp_path, _EXACT) == 0
    assert (tmp_path / "base-observed").read_text(encoding="utf-8") == "first"
    assert (tmp_path / "second-observed").is_file()
    assert (tmp_path / "exact-observed").read_text(encoding="utf-8") == "exact"


@pytest.mark.parametrize(
    ("node", "selection", "mark", "status"),
    [
        (_EXACT.replace("True", "missing"), "", "", 4),
        (_EXACT, "test_first", "", 2),
        (_EXACT, "", "@pytest.mark.live\n", 2),
        (_EXACT, "", "@pytest.mark.skip\n", 1),
    ],
)
def test_missing_or_unexercised_exact_case_cannot_pass(
    tmp_path: Path,
    node: str,
    selection: str,
    mark: str,
    status: int,
) -> None:
    assert _audit(tmp_path, node, selection, mark) == status
    assert not (tmp_path / "exact-observed").exists()
    assert (tmp_path / "base-observed").exists() == (status == 1)
