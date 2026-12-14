#!/usr/bin/env python3
# Select a private pytest parent for make check and make check-persistent.
"""Never let pytest clear an existing directory, including an override path."""

import tempfile
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from storage_probe import Storage, inspect_storage

ROUTINE_ROOT: Final = "COMPUTE_OPS_TEST_TMPDIR"
PERSISTENT_ROOT: Final = "COMPUTE_OPS_PERSISTENT_TMPDIR"
_RAM_ROOTS: Final = (Path("/tmp"), Path("/dev/shm"))  # noqa: S108 -- parents only


@dataclass(frozen=True, slots=True)
class Choice:
    """Parent directory and its selection policy, not a pytest deletion target."""

    parent: Path
    reason: str
    ram_only: bool = False


def choices(env: Mapping[str, str], *, persistent: bool) -> Iterator[Choice]:
    """Honor a mode-specific override exclusively; otherwise try safe defaults."""
    key = PERSISTENT_ROOT if persistent else ROUTINE_ROOT
    if key in env:
        path = Path(env[key])
        if not path.is_absolute():
            message = f"{key} must name an absolute directory"
            raise ValueError(message)
        yield Choice(path, key)
        return
    if not persistent:
        for root in _RAM_ROOTS:
            yield Choice(root, "automatic tmpfs", ram_only=True)
    try:
        default = env.get("PYTEST_DEBUG_TEMPROOT") or tempfile.gettempdir()
        yield Choice(Path(default), "pytest default")
    except FileNotFoundError:
        if not persistent:
            raise
    if persistent:
        yield Choice(Path.cwd(), "checkout filesystem")


@contextmanager
def workspace(
    candidates: Iterator[Choice],
    *,
    persistent: bool,
    inspect: Callable[[Path], Storage] = inspect_storage,
) -> Iterator[tuple[Path, Storage, str]]:
    """Only retry selection failures, never exceptions from the test run itself."""
    failures = []
    for choice in candidates:
        try:
            root = choice.parent.resolve(strict=True)
            storage = inspect(root)
            _require(storage, choice, persistent=persistent)
            temp = tempfile.TemporaryDirectory(prefix="compute-ops-", dir=root)
        except OSError as error:
            failures.append(f"{choice.reason}: {error}")
            continue
        with temp as private:
            directory = Path(private)
            _verify(directory, storage, inspect)
            yield directory / "pytest", storage, choice.reason
            return
    key = PERSISTENT_ROOT if persistent else ROUTINE_ROOT
    message = f"No suitable test directory. Set {key}. " + "; ".join(failures)
    raise OSError(message)


def _verify(
    directory: Path,
    expected: Storage,
    inspect: Callable[[Path], Storage],
) -> None:
    """Reject a changed filesystem before exposing any path to pytest."""
    if inspect(directory) != expected:
        message = "Storage changed during setup"
        raise OSError(message)


def _require(storage: Storage, choice: Choice, *, persistent: bool) -> None:
    """Reject unknown persistent storage and unverified automatic RAM choices."""
    if persistent and not storage.persistent:
        message = f"Cannot verify persistent storage ({storage.kind})"
        raise OSError(message)
    if choice.ram_only and storage.kind != "tmpfs":
        message = "Not tmpfs"
        raise OSError(message)
