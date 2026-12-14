#!/usr/bin/env python3
# Exercise patch alias assignment semantics with make pytest.
"""Unpacking must resolve all sources before any destination changes identity."""

from pathlib import Path

import pytest
from patch_sites import sites


@pytest.mark.parametrize(
    "assignment",
    [
        "attr, env = monkeypatch.setattr, monkeypatch.setenv",
        "[attr, env] = [monkeypatch.setattr, monkeypatch.setenv]",
        "(attr, env) = [monkeypatch.setattr, monkeypatch.setenv]",
        "attr, [env, _] = monkeypatch.setattr, (monkeypatch.setenv, x)",
        "both = attr, env = monkeypatch.setattr, monkeypatch.setenv",
    ],
)
def test_unpacked_aliases_retain_each_method(assignment: str) -> None:
    code = f"""import service
def configure(monkeypatch):
    {assignment}
    env('MODE', 'test')
    attr(service, 'run', fake)
"""
    (_, env, _), (_, attr, _) = sites(Path("setup.py"), code.encode())
    assert env.mechanism == "pytest.MonkeyPatch.setenv"
    assert env.targets == ("os.environ",)
    assert attr.mechanism == "pytest.MonkeyPatch.setattr"
    assert attr.targets == ("service.run",)


def test_swapped_bindings_use_the_original_values() -> None:
    source = b"""def configure(monkeypatch, unrelated):
    first = monkeypatch.setenv
    second = unrelated.setenv
    first, second = second, first
    first('ordinary', value)
    second('patched', value)
"""
    ((line, site, _),) = sites(Path("swap.py"), source)
    assert line == 6
    assert site.mechanism == "pytest.MonkeyPatch.setenv"


def test_unpacked_mock_and_ordinary_method_do_not_leak_across_scopes() -> None:
    source = b"""from unittest.mock import patch as change
def configure(other):
    from unittest.mock import patch as substitute
    change, alter = other.patch, substitute.object
    change('ordinary')
    alter(service, 'run')
change('service.send')
"""
    found = sites(Path("setup.py"), source)
    assert [(site.scope, site.mechanism) for _, site, _ in found] == [
        ("configure", "unittest.mock.patch.object"),
        ("<module>", "unittest.mock.patch"),
    ]
