#!/usr/bin/env python3
# Check with make pytest that the random sequences run only when asked for.
"""Naming keeps them out of collection; the Makefile keeps them out of checks."""

import re
import tomllib
from pathlib import Path

from run_tests import MODEL

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "tests" / "model"
_RULE = re.compile(r"^([A-Za-z][\w-]*):(?!=)(.*)$")
_ROUTINE = [
    "check",
    "check-persistent",
    "test",
    "test-persistent",
    "check-xfs-hybrid",
    "pytest-xfs-contracts",
    "pytest-xfs-parallel",
]


def _rules() -> dict[str, tuple[list[str], list[str]]]:
    rules: dict[str, tuple[list[str], list[str]]] = {}
    recipe: list[str] = []
    for line in (ROOT / "Makefile").read_text().splitlines():
        if found := _RULE.match(line):
            recipe = []
            rules[found[1]] = (found[2].split(), recipe)
        elif line.startswith("\t"):
            recipe.append(line)
    return rules


def test_no_check_target_runs_the_batch() -> None:
    rules, pending, reached = _rules(), list(_ROUTINE), set[str]()
    while pending:
        target = pending.pop()
        reached.add(target)
        needed, recipe = rules[target]
        pending += needed
        assert not re.search("check-model|run_tests.py model", "".join(recipe))
    assert "check-model" not in reached


def test_only_the_regressions_are_collected_unless_named() -> None:
    found = [*MODELS.rglob("test_*.py"), *MODELS.rglob("*_test.py")]
    assert found == [MODELS / "test_model_regressions.py"]
    assert not list(MODELS.rglob("conftest.py"))
    with (ROOT / "pyproject.toml").open("rb") as stream:
        assert "python_files" not in tomllib.load(stream)["tool"]["pytest"]


def test_every_model_test_file_is_named_in_the_opt_in_run() -> None:
    defining = {
        path.relative_to(ROOT).as_posix()
        for path in MODELS.glob("model_*.py")
        if re.search(rb"^def test_", path.read_bytes(), re.MULTILINE)
    }
    assert defining == set(MODEL)
