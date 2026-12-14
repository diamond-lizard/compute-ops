#!/usr/bin/env python3
# Exercise runtime substitution discovery on inert Python inputs with make pytest.
"""Cover fixture aliases, patch decorators and non-patching lookalikes."""

from pathlib import Path

import pytest
from patch_sites import sites


@pytest.mark.parametrize(
    "body",
    [
        "monkeypatch.setattr('sys.stdin', stream)",
        "monkeypatch.delattr(service, 'fetch')",
        "monkeypatch.setitem(options, 'key', value)",
        "monkeypatch.delitem(options, 'key')",
        "monkeypatch.setenv('KEY', value)",
        "monkeypatch.delenv('KEY')",
        "monkeypatch.chdir(root)",
        "monkeypatch.syspath_prepend(root)",
        "mp = monkeypatch; alias = mp.setattr; alias(service, 'fetch', fake)",
        "p.MonkeyPatch().setattr(service, 'fetch', fake)",
        "with monkeypatch.context() as mp: mp.setenv(name, value)",
        "with p.MonkeyPatch.context() as mp: mp.delattr(service, 'fetch')",
        "mocker.patch('engine.fetch')",
        "mocker.patch.object(service, 'fetch')",
        "mocker.patch.dict(options, values)",
        "mocker.patch.multiple(service, fetch=fake)",
        "alias = mocker.patch; alias.object(service, 'fetch')",
    ],
)
def test_runtime_mutations_in_fixture_consumers(body: str) -> None:
    code = f"import pytest as p\nasync def run(monkeypatch, mocker):\n    {body}"
    ((line, site, _),) = sites(Path("sample.py"), code.encode())
    assert line == 3
    assert site.scope == "run"
    assert site.mechanism.startswith(("pytest.MonkeyPatch.", "pytest_mock."))


@pytest.mark.parametrize(
    "source",
    [
        "from unittest.mock import patch as p\n@p('pkg.fetch')\ndef test(): pass",
        "import unittest.mock as m\nwith m.patch.object(pkg, 'fetch'): pass",
        "from unittest import mock\nmock.patch.dict(options, {})",
        "import unittest.mock\nunittest.mock.patch.multiple(pkg, fetch=fake)",
        "from unittest.mock import patch\napply = patch.object\napply(pkg, 'fetch')",
        "from pytest import MonkeyPatch as MP\ndef f(p: MP): p.setattr(pkg, 'v', 1)",
        "import pytest\ndef f(p: 'pytest.MonkeyPatch'): p.setattr(pkg, 'v', 1)",
        "from pytest_mock import MockerFixture as MF\ndef f(p: MF): p.patch('pkg.x')",
        "from pytest_mock.plugin import MockerFixture as M\ndef f(p:M): p.patch('x')",
        "from _pytest.monkeypatch import MonkeyPatch as MP\nMP().setattr(pkg, 'x', f)",
    ],
)
def test_aliases_and_typed_helpers_are_not_exempt(source: str) -> None:
    ((_, site, _),) = sites(Path("helper.py"), source.encode())
    assert site.mechanism.endswith(("patch", "object", "dict", "multiple", "setattr"))


def test_import_and_assignment_aliases_resolve_both_conditional_targets() -> None:
    code = b"""from library import first as a, second as b
import pytest as p
class Examples:
    def trial(self, patch: p.MonkeyPatch):
        target = a if choice else b
        patch.setattr(target, 'write', replacement)
"""
    ((_, site, _),) = sites(Path("example.py"), code)
    assert site.scope == "Examples.trial"
    assert site.targets == ("library.first.write", "library.second.write")


def test_unrelated_patch_methods_and_injected_doubles_are_allowed() -> None:
    code = b"""from unittest.mock import Mock, MagicMock, patch
# patch('not.executed')
def client(monkeypatch, transport):
    transport.patch('data')
    send(Mock(), MagicMock(), "monkeypatch.setattr")
    return monkeypatch

def other(patch):
    patch.object(service, 'method')
"""
    assert not list(sites(Path("ordinary.py"), code))
