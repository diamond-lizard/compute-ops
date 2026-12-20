"""Check sealed collection and strict outcomes with real pytest sessions."""

import json
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
from xfs_hybrid_evidence import Phases, require_passed

_QUALITY = Path(__file__).resolve().parent
_NODE = "tests/test_sample.py::test_param"
_SCRIPT = """
import json, sys
import pytest
from xfs_hybrid_evidence import Observer

selectors, expected = json.loads(sys.argv[1]), json.loads(sys.argv[2])
observer = Observer(selectors, expected)
options = [*json.loads(sys.argv[3]), '-q', '-m', 'not live', '-p', 'no:cacheprovider']
pinned = ['-c', 'pyproject.toml', '--rootdir', '.', '--confcutdir', '.']
status = pytest.main([*options, *pinned], plugins=[observer])
print(json.dumps({'ids': observer.ids, 'phases': observer.phases}))
sys.exit(int(status))
"""
_SOURCE = """
from pathlib import Path
import pytest

def test_ok():
    Path('observed').write_text('ran', encoding='utf-8')

@pytest.mark.parametrize('value', ['a', 'b'])
def test_param(value):
    assert value
"""
type Run = tuple[int, list[str], dict[str, Phases]]


def _run(tmp_path: Path, extra: str, plan: list[object]) -> Run:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    sample = tmp_path / "tests" / "test_sample.py"
    sample.write_text(_SOURCE + extra, encoding="utf-8")
    command = [sys.executable, "-B", "-c", _SCRIPT, *map(json.dumps, plan)]
    result = subprocess.run(  # noqa: S603
        command,
        cwd=tmp_path,
        env={"PYTHONPATH": str(_QUALITY)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    data = json.loads(result.stdout.splitlines()[-1])
    return result.returncode, data["ids"], cast("dict[str, Phases]", data["phases"])


@pytest.mark.parametrize(
    "plan",
    [
        [["tests/test_sample.py::test_gone"], None, ["tests"]],
        [[], [f"{_NODE}[a]"], ["tests"]],
    ],
)
def test_stale_or_drifted_selection_stops_before_any_case_runs(
    tmp_path: Path, plan: list[object]
) -> None:
    status, _, _ = _run(tmp_path, "", plan)
    assert status == 2
    assert not (tmp_path / "observed").exists()


def test_the_derived_subset_runs_and_passes_every_phase(tmp_path: Path) -> None:
    ids = [f"{_NODE}[a]", f"{_NODE}[b]"]
    status, seen, phases = _run(tmp_path, "", [[_NODE], ids, ids])
    assert status == 0
    assert not (tmp_path / "observed").exists()
    require_passed(seen, phases)
    assert sorted(seen) == ids


@pytest.mark.parametrize(
    ("extra", "status"),
    [
        ("\ndef test_bad():\n    assert False\n", 1),
        ("\n@pytest.mark.skip\ndef test_skipped():\n    pass\n", 0),
    ],
)
def test_a_failed_or_skipped_case_is_never_an_ordinary_pass(
    tmp_path: Path, extra: str, status: int
) -> None:
    code, seen, phases = _run(
        tmp_path, extra, [["tests/test_sample.py"], None, ["tests"]]
    )
    assert code == status
    with pytest.raises(ValueError, match="Not an ordinary pass"):
        require_passed(seen, phases)
