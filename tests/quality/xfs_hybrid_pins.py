"""Verify the effective pytest configuration and item locations before any case."""

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path


class Pins:
    """Refuse a session whose options, cache, root, or test paths differ."""

    def __init__(self, root: Path) -> None:
        """Pin the resolved checkout root."""
        self.root = root

    def _verify(self, session: pytest.Session) -> None:
        config = session.config
        pyproject = self.root / "pyproject.toml"
        if config.rootpath.resolve() != self.root or config.inipath is None:
            message = "Effective pytest root differs from the checkout"
            raise ValueError(message)
        if config.inipath.resolve() != pyproject:
            message = "Effective pytest configuration is not the checkout pyproject"
            raise ValueError(message)
        if config.option.markexpr != "not live" or config.getini("addopts") != []:
            message = "Effective pytest marker expression or addopts differ"
            raise ValueError(message)
        if not config.pluginmanager.is_blocked("cacheprovider"):
            message = "The pytest cache provider is enabled"
            raise ValueError(message)
        tests = self.root / "tests"
        outside = [i.nodeid for i in session.items if not _under(i.path, tests)]
        if outside:
            message = f"Item is not physically under the pinned tests: {outside[0]}"
            raise ValueError(message)

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session: pytest.Session) -> None:
        """Check the pins after collection and before any fixture or body."""
        if session.testsfailed:
            return
        try:
            self._verify(session)
        except ValueError as error:
            pytest.exit(str(error), returncode=2)


def _under(path: Path, tests: Path) -> bool:
    return path.resolve().is_relative_to(tests)
