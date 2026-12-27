#!/usr/bin/env python3
# Resolve the selected state root and create only private directory components.
"""Never turn a dangling alias or traversal into a new installation."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.core.state.publication_inputs import Protection
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.publication_inputs import Inspect


class Inputs(Protocol):
    """The protected part of the creating operation's storage declaration."""

    @property
    def protected(self) -> tuple[Path, ...]:
        """Return input paths that destination preparation must preserve."""
        ...

    @property
    def input_stat(self) -> Inspect:
        """Return the metadata reader for protected input identities."""
        ...


def bindings(root: Path, source: Inputs | None) -> Protection | None:
    """No declared inputs is distinct from an unchecked, non-creating writer."""
    if source is None or not source.protected:
        return None
    return Protection.capture(root, source.protected, source.input_stat)


def real_root(root: Path) -> Path:
    """Return where ``root`` really leads, with its absent components appended."""
    try:
        path, missing = _ancestor(root)
        usable = bool(missing) or path.is_dir()
    except OSError as error:
        reason = f"{error.strerror}; check its links and that the disk is mounted"
        message = f"Cannot use state directory {root}: {reason}"
        raise StateError(message) from error
    if not usable:
        message = f"State directory {root} is not a directory"
        raise StateError(message)
    return path.joinpath(*reversed(missing))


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


def prepare_root(
    root: Path, *, create: bool, inputs: Inputs | None
) -> tuple[Path, Protection | None]:
    """Allow an existing root alias; require missing components to be ordinary."""
    path, missing = _ancestor(root)
    if missing and not create:
        message = f"Cannot lock missing state directory {root}"
        raise StateError(message)
    evidence = bindings(path, inputs)
    for name in reversed(missing):
        path = path / name
        _create(path)
    return path, evidence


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
