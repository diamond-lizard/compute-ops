#!/usr/bin/env python3
# Exercise fixture type and unpacking resolution with make pytest.
"""Reject hidden substitutions without classifying unrelated objects as fixtures."""

from pathlib import Path

import pytest
from patch_sites import sites


def _calls(source: str) -> list[str]:
    """Inspect inert examples without importing their dependencies."""
    return [site.mechanism for _, site, _ in sites(Path("sample.py"), source.encode())]


@pytest.mark.parametrize(
    "hint",
    [
        "pytest.MonkeyPatch | None",
        "'None | pytest.MonkeyPatch'",
        "Optional[MP]",
        "'Optional[pytest.MonkeyPatch]'",
        "Union[Other, 'MP', None]",
        "Other | None | MP",
    ],
)
def test_optional_helper_retains_monkeypatch_identity(hint: str) -> None:
    code = f"""import pytest
from pytest import MonkeyPatch as MP
from typing import Optional, Union

def configure(mp: {hint} = None):
    if mp is not None:
        mp.setenv('MODE', 'test')
"""
    assert _calls(code) == ["pytest.MonkeyPatch.setenv"]


@pytest.mark.parametrize(
    "declaration",
    [
        "type Helper = F",
        "type Helper = F | None",
        "type Helper = t.Optional[F]",
        "type Helper = 't.Union[None, F]'",
        "type First = F\ntype Helper = First | None",
        "Helper: t.TypeAlias = 'F | None'",
        "Helper = t.Optional[F]",
    ],
)
def test_fixture_aliases_reach_mocker_helpers(declaration: str) -> None:
    code = f"""import typing as t
from pytest_mock import MockerFixture as F
{declaration}
def configure(helper: 'Helper'):
    helper.patch.object(service, 'send')
"""
    assert _calls(code) == ["pytest_mock.MockerFixture.patch.object"]


def test_explicit_monkeypatch_alias_and_mixed_union() -> None:
    code = """import pytest
from pytest_mock import MockerFixture
type MP = pytest.MonkeyPatch
def configure(mp: MP, either: MP | MockerFixture):
    mp.chdir(root)
    either.patch('service.send')
    either.setenv('MODE', 'test')
"""
    assert _calls(code) == [
        "pytest.MonkeyPatch.chdir",
        "pytest_mock.MockerFixture.patch",
        "pytest.MonkeyPatch.setenv",
    ]


@pytest.mark.parametrize(
    "hint",
    ["Other | None", "list[MP]", "Optional[Other]", "'Other[MP]'", "'bad syntax!'"],
)
def test_unrelated_or_container_types_do_not_grant_fixture_identity(hint: str) -> None:
    code = f"""from pytest import MonkeyPatch as MP
from typing import Optional
type Helper = {hint}
def configure(client: Helper):
    client.setenv('MODE', 'test')
    client.patch('value')
"""
    assert not _calls(code)
