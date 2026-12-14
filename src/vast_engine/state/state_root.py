#!/usr/bin/env python3
# Resolve the selected state root and create only private directory components.
"""Never turn a dangling alias or traversal into a new installation."""

from pathlib import Path

from vast_engine.state.schema import StateError


def existing_root(root: Path) -> Path | None:
    """Distinguish genuine absence from a dangling or inaccessible alias."""
    path, missing = _ancestor(root)
    return None if missing else path


def _ancestor(root: Path) -> tuple[Path, list[str]]:
    if ".." in root.parts:
        message = f"Refusing path traversal in state directory {root}"
        raise StateError(message)
    missing: list[str] = []
    path = root.absolute()
    while not _present(path):
        missing.append(path.name)
        path = path.parent
    return path.resolve(strict=True), missing


def prepare_root(root: Path, *, create: bool) -> Path:
    """Allow an existing root alias; require missing components to be ordinary."""
    path, missing = _ancestor(root)
    if missing and not create:
        message = f"Cannot lock missing state directory {root}"
        raise StateError(message)
    for name in reversed(missing):
        path = path / name
        _create(path)
    return path


def _present(path: Path) -> bool:
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _create(path: Path) -> None:
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        if path.is_symlink() or not path.is_dir():
            message = f"Unexpected entry while preparing {path}"
            raise StateError(message) from None
