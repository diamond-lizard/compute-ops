#!/usr/bin/env python3
# Check name and annotation evidence together with make pytest.
"""A conventional parameter name must not mask a helper's annotated fixture."""

from pathlib import Path

import pytest
from patch_policy import PatchPolicy


def _diagnostics(parameter: str) -> list[str]:
    """Inspect both possible operations without importing either fixture library."""
    name = parameter.partition(":")[0]
    code = f"""import pytest
from pytest_mock import MockerFixture as Fixture
type MP = pytest.MonkeyPatch
def configure({parameter}):
    {name}.setenv('MODE', 'test')
    {name}.patch('service.send')
"""
    return list(PatchPolicy([]).check(Path("helper.py"), code.encode()))


@pytest.mark.parametrize(
    "parameter",
    [
        "mocker: pytest.MonkeyPatch",
        "monkeypatch: Fixture",
        "class_mocker: 'MP | None' = None",
        "monkeypatch: 'Fixture | None' = None",
        "mocker: MP | Fixture",
        "monkeypatch: 'MP | Fixture'",
    ],
)
def test_conventional_and_annotated_identities_are_both_visible(parameter: str) -> None:
    environment, replacement = _diagnostics(parameter)
    assert "pytest.MonkeyPatch.setenv" in environment
    assert "pytest_mock.MockerFixture.patch" in replacement


@pytest.mark.parametrize(
    ("parameter", "mechanism"),
    [
        ("monkeypatch", "pytest.MonkeyPatch.setenv"),
        ("session_mocker", "pytest_mock.MockerFixture.patch"),
        ("monkeypatch: MP", "pytest.MonkeyPatch.setenv"),
        ("mocker: Fixture", "pytest_mock.MockerFixture.patch"),
        ("module_mocker: 'Fixture | None' = None", "pytest_mock.MockerFixture.patch"),
    ],
)
def test_one_identity_reports_only_its_own_method_once(
    parameter: str,
    mechanism: str,
) -> None:
    (issue,) = _diagnostics(parameter)
    assert mechanism in issue


def test_neither_identity_is_inferred_for_an_unrelated_helper() -> None:
    assert not _diagnostics("client: Other | None = None")
